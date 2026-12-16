from core.thumbnail import get_image_dimensions, get_valid_thumbnail_from_mtd
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

# Nombre de couches traitées en parallèle au sein d'un même lot (~20 couches
# max par appel, cf. entree_carto.py). Chaque couche déclenche 1 requête CSW
# + 0-N requêtes HEAD/GET pour ses vignettes : c'est I/O-bound, donc des
# threads suffisent (pas besoin de multiprocessing). Rester modéré pour ne
# pas surcharger data.geopf.fr ; ajustable via variable d'environnement.
DEFAULT_MAX_WORKERS = 8
# Borne haute pour éviter de saturer le pool de connexions HTTP (voir core.requester)
MAX_MAX_WORKERS = 20


def get_max_workers():
    raw = os.environ.get("ENTREE_CARTO_MAX_WORKERS", str(DEFAULT_MAX_WORKERS))
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = DEFAULT_MAX_WORKERS
    return min(MAX_MAX_WORKERS, max(1, value))

def merge_service_de_recherche_infos(mtd_urls_layers, config, verbose=False):
    to_process = []
    for item in mtd_urls_layers:
        if 'layer_name' in item:
            layerType = item["type"]
            layerName = item['layer_name']
            if layerType == "TMS":
                layerID = layerName + "$GEOPORTAIL:GPP:" + layerType
            else:
                layerID = layerName + "$GEOPORTAIL:OGC:" + layerType
            if layerID in config["layers"]:
                to_process.append((config["layers"][layerID], item))

    if not to_process:
        return config

    max_workers = get_max_workers()
    if verbose:
        env_value = os.environ.get("ENTREE_CARTO_MAX_WORKERS")
        env_display = env_value if env_value is not None else "<non définie>"
        print(
            f" --> Lot service-recherche : {len(to_process)} couche(s), "
            f"workers={max_workers} (ENTREE_CARTO_MAX_WORKERS={env_display})"
        )

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(merge_layer_infos, layer, item, verbose): layer.get("name", "?")
            for layer, item in to_process
        }
        for future in as_completed(futures):
            # Remonte les exceptions éventuelles (sinon elles seraient
            # silencieusement avalées par le thread), avec le nom de la
            # couche concernée pour faciliter le diagnostic.
            try:
                future.result()
            except Exception as exc:
                layer_name = futures[future]
                print(f"Erreur lors du traitement de la couche {layer_name} : {exc}")
    return config
    
def merge_layer_infos(layer, merged_item, verbose=False):
    """
    Fusionne les métadonnées d'un élément merged_item dans le dictionnaire layer.
    Args:
        layer (dict): Dictionnaire à mettre à jour
        merged_item (dict): Dictionnaire avec les métadonnées à fusionner
    Returns:
        None: Le dictionnaire layer est mis à jour en place
    """
    props = {
        "thumbnail": "",
        "producer": "",
        "thematic": [],
        "metadata_urls": []
    }

    # INFO :
    # Recherche de la vignette dans extra, puis dans les métadonnées
    # Si une vignette est disponible et valide dans le fichier edito.json, 
    # elle a priorité sur celle des métadonnées
    layerThumbnail = None
    
    # Recherche de la vignette dans les métadonnées
    for url in merged_item["metadata_urls"]:
        thumbnail = get_valid_thumbnail_from_mtd(url, 360, 360, verbose=verbose)
        if thumbnail is not None:
            layerThumbnail = thumbnail
            break  # On s'arrête dès qu'on trouve une vignette valide
    
    # Recherche de la vignette dans extra._search.thumbnail
    if 'extra' in merged_item and '_search' in merged_item['extra'] and 'thumbnail' in merged_item['extra']['_search']:
        layerThumbnail = merged_item['extra']['_search']['thumbnail']
        
    if layerThumbnail:
        props["thumbnail"] = layerThumbnail
        
    # Recherche de la vignette dans l'edito.json !
    if 'thumbnail' in merged_item:
        image = get_image_dimensions(merged_item["thumbnail"])
        if image and image['width'] <= 360 and image['height'] <= 360:
            props["thumbnail"] = merged_item["thumbnail"]
    
    # Fusion des thématiques, producteurs et URLs de métadonnées
    if 'theme' in merged_item:
        props["thematic"] = list(
            set(list(map(str.strip, merged_item["theme"].split(','))) + 
                list(map(str.strip, layer.get("thematic", []))))
        )
    if 'producers' in merged_item:
        props["producer"] = merged_item["producers"]
    if 'metadata_urls' in merged_item:
        props["metadata_urls"] = merged_item["metadata_urls"]
    layer.update(props)
    if verbose:
        print(f" --> layer : {layer['name']} : merged infos : {props} ")

def merge_layer_edito_infos(layer, merged_item, verbose=False):
    """
    Fusionne les métadonnées d'un élément merged_item dans le dictionnaire layer.
    Args:
        layer (dict): Dictionnaire à mettre à jour
        merged_item (dict): Dictionnaire avec les infos éditoriales à fusionner
    Returns:
        None: Le dictionnaire layer est mis à jour en place
    """
    props = {
        "producer": [],
        "thematic": [],
        "thumbnail": "",
        "base": False,
        "title": "",
    }
    def ensure_list(value):
        if value is None:
            return []
        if isinstance(value, str):
            return list(map(str.strip, value.split(',')))
        if isinstance(value, list):
            return list(map(str.strip, value))
        return []

    if 'thematic' in merged_item:
        props["thematic"] = list({
            v.strip() for v in ensure_list(merged_item["thematic"]) if v and v.strip()
        })
    elif "thematic" in layer:
        props["thematic"] = ensure_list(layer["thematic"])
        
    if 'producer' in merged_item:
        props["producer"] = list({
            v.strip() for v in ensure_list(merged_item["producer"]) if v and v.strip()
        })
    elif "producer" in layer:
        props["producer"] = ensure_list(layer["producer"])
    
    if 'thumbnail' in merged_item and merged_item['thumbnail']:
        props["thumbnail"] = merged_item["thumbnail"]
    elif "thumbnail" in layer:
        props["thumbnail"] = layer["thumbnail"]
        
    if 'base' in merged_item:
        props["base"] = merged_item["base"]
    elif 'base' in layer:
        props["base"] = layer["base"]

    # priority : posée uniquement si l'édito la fournit (toujours prioritaire).
    # Sinon, elle est calculée plus tard par set_layers_priority.
    if merged_item.get('priority') is not None:
        props["priority"] = merged_item["priority"]
    
    if 'title' in merged_item and merged_item['title']:
        props["title"] = merged_item["title"]
    elif "title" in layer:
        props["title"] = layer["title"]
    if 'globalConstraint' in merged_item and 'noConstraint' in merged_item["globalConstraint"]:
        layer["globalConstraint"].update(merged_item["globalConstraint"])
    
    layer.update(props)
    if verbose:
        print(f" --> layer : {layer['name']} : merged edito infos : {props} ")

def merge_edito(edito, config, verbose=False):
    for layerID, layer in edito["layers"].items():
        if layerID in config["layers"]:
            merge_layer_edito_infos(config["layers"][layerID], layer, verbose=verbose)
    del edito["layers"]
    config.update(edito)
    if verbose:
        with open('./edito_merged.json', "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
    return config