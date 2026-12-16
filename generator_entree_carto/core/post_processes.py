def filter_layers(layers_dict, verbose=False):
    """
    Filtre les couches dans un dictionnaire en fonction de conditions données.
    Ce code sélectionne uniquement les couches 
    - dont la projection n’est pas LAMB93 ou EPSG:2154 et 
    - dont le type de service est WMTS, WMS ou TMS.
    - sauf les couches WMTS dont l’unique format est image/x-bil;bits=32.
    - définit le style courant uniquement pour les WMS avec BIL32, PNG et plusieurs styles.
    
    Args:
        layers_dict (dict): Dictionnaire des couches à filtrer
    
    Returns:
        dict: Dictionnaire des couches filtrées
    """
    if verbose:
        print(" --> Filtrage des couches selon projection et type de service ")
    
    filtered_layers = {}

    for layer_id, layer in layers_dict.items():
        # Vérifie la projection
        projection = layer.get("defaultProjection", "")
        if "IGNF:LAMB93" in projection or "EPSG:2154" in projection:
            if "WMS" not in layer.get("serviceParams", {}).get("id", ""):
                if verbose:
                    print(f"Exclusion {layer_id} : projection {projection}")
                continue

        # Vérifie le type de service
        service_params = layer.get("serviceParams", {})
        service_id = service_params.get("id", "") if isinstance(service_params, dict) else ""
        if not any(s in service_id for s in ["WMTS", "WMS", "TMS"]):
            if verbose:
                print(f"Exclusion {layer_id} : service {service_id}")
            continue

        formats = layer.get("formats", [])
        if (
            "WMTS" in service_id
            and isinstance(formats, list)
            and len(formats) == 1
            and isinstance(formats[0], dict)
            and formats[0].get("name") == "image/x-bil;bits=32"
        ):
            if verbose:
                print(f"Exclusion {layer_id} : unique format image/x-bil;bits=32")
            continue

        if "WMS" in service_id:
            styles = layer.get("styles", [])
            if isinstance(formats, list) and isinstance(styles, list) and styles:
                format_names = {
                    format_config.get("name")
                    for format_config in formats
                    if isinstance(format_config, dict)
                }
                if (
                    {"image/x-bil;bits=32", "image/png"}.issubset(format_names)
                    and len(styles) > 1
                ):
                    current_style_index = next(
                        (
                            index
                            for index, style in enumerate(styles)
                            if isinstance(style, dict)
                            and style.get("name") not in (None, "", "normal")
                        ),
                        None,
                    )
                    if current_style_index is not None:
                        for index, style in enumerate(styles):
                            if isinstance(style, dict):
                                style["current"] = index == current_style_index

        # Si les deux conditions sont OK, on garde la couche
        filtered_layers[layer_id] = layer

    return filtered_layers

def filter_specific_duplicates(input_dict, verbose=False):
    """
    Filtre un dictionnaire en supprimant les entrées où:
    - Le 'name' est dupliqué  (y compris les noms formatés avec _wms/_wmts)
    - ET l'entrée a 'serviceParams' contenant 'WMS'
    - ET l'autre entrée avec même 'name' a 'serviceParams' = 'WMTS'
    
    Args:
        input_dict (dict): Dictionnaire à filtrer
        
    Returns:
        dict: Dictionnaire filtré
    """
    if verbose:
        print(" --> Filtrage des couches WMS dupliquant une couche WMTS ")
        
    # Dictionnaire pour tracker les names et leurs serviceParams
    base_name_tracker = {}
    
    # Premier passage: compiler les informations sur les doublons
    for key, entity in input_dict.items():
        if "name" in entity and "serviceParams" in entity:
            name = entity["name"]
            service_params = str(entity["serviceParams"])
            
            # Extraire le nom de base (sans _wms, _wmts, _wmsr)
            suffixes = ["_wms", "_wmts", "_wmsr"]
            for suffix in suffixes:
                if name.endswith(suffix):
                    base_name = name[:-len(suffix)]
                    break
                else:
                    base_name = name

            if base_name not in base_name_tracker:
                base_name_tracker[base_name] = {
                    'count': 1,
                    'wms_keys': [],
                    'wmts_keys': [],
                    'other_keys': []
                }
            else:
                base_name_tracker[base_name]['count'] += 1
                
            if "WMS" in service_params:
                base_name_tracker[base_name]['wms_keys'].append(key)
            elif "WMTS" in service_params:
                base_name_tracker[base_name]['wmts_keys'].append(key)
            else:
                base_name_tracker[base_name]['other_keys'].append(key)
    
    # Identifier les clés à supprimer
    keys_to_remove = set()
    
    for base_name, info in base_name_tracker.items():
        # S'il y a un doublon avec à la fois WMTS et WMS
        if info['count'] > 1 and info['wmts_keys'] and info['wms_keys']:
            if verbose:
                for k in info['wms_keys']:
                    print(f"Suppression de la couche WMS dupliquée : {k} (base_name={base_name})")
            # On garde le WMTS et on supprime le WMS
            keys_to_remove.update(info['wms_keys'])
    
    # Créer le dictionnaire résultat
    return {k: v for k, v in input_dict.items() if k not in keys_to_remove}

def add_layers_default_values(layers, verbose=False):
    """
    Ajoute des valeurs par défaut pour certaines clés manquantes dans les couches.
    Args:
        layers (dict): Dictionnaire des couches à traiter
    Returns:
        dict: Dictionnaire des couches avec les valeurs par défaut ajoutées
    """
    if verbose:
        print(" --> Ajout des valeurs par défaut aux couches ")
        
    for layerID, layer in layers.items():
        # Ajoute la propriété key (utile pour l'entrée carto)
        layer['key'] = layerID
        if "producer" not in layer or len(layer["producer"]) == 0 or layer["producer"] == [""]:
            layer["producer"] = ["Autres"]
            if verbose:
                print(f"Ajout du producteur par défaut pour la couche {layerID}")
        if "thematic" not in layer or len(layer["thematic"]) == 0 or layer["thematic"] == [""]:
            layer["thematic"] = ["Autres"]
            if verbose:
                print(f"Ajout de la thématique par défaut pour la couche {layerID}")
        if "base" not in layer:
            layer["base"] = False
    return layers

def _not_empty(value):
    """Vrai si value est une chaîne non vide (hors espaces) ou une liste contenant au moins un élément non vide."""
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, list):
        return any(_not_empty(v) if isinstance(v, str) else v is not None for v in value)
    return False

def set_layers_priority(layers, verbose=False):
    """
    Calcule le champ priority de chaque couche.

    Règles (la première qui s'applique gagne) :
      - priority déjà présente : valeur fournie par l'édito, conservée (seule source de la valeur 2)
      - base à true : 1
      - thumbnail ET metadata_urls ET description non vides : 3
      - thumbnail OU metadata_urls non vide : 4
      - sinon : 0

    Args:
        layers (dict): Dictionnaire des couches à traiter
        verbose (bool): Affiche les infos de calcul si True
    Returns:
        dict: Les couches avec le champ priority renseigné
    """
    for layerID, layer in layers.items():
        if layer.get("priority") is not None:
            if verbose:
                print(f"Priorité éditoriale conservée pour la couche {layerID} : {layer['priority']}")
            continue
        has_thumbnail = _not_empty(layer.get("thumbnail"))
        has_metadata = _not_empty(layer.get("metadata_urls"))
        has_description = _not_empty(layer.get("description"))
        if layer.get("base") is True:
            priority = 1
        elif has_thumbnail and has_metadata and has_description:
            priority = 3
        elif has_thumbnail or has_metadata:
            priority = 4
        else:
            priority = 0
        layer["priority"] = priority
        if verbose:
            print(f"Priorité calculée pour la couche {layerID} : {priority}")
    return layers

def convert_thematic(layers, convert_table, verbose=False, edito=None):
    """
    Remplace les identifiants de thématiques par leur nom dans chaque couche.

    Args:
        layers (dict): Dictionnaire des couches à traiter
        convert_table (list): Liste d'objets {"id": ..., "name": ...} pour la conversion
        verbose (bool): Affiche les infos de conversion si True

    Returns:
        dict: Dictionnaire des couches avec les thématiques converties
    """
    # Conversion de la liste d'objets en dict {id: name}
    convert_dict = {item["id"]: item["name"] for item in convert_table}
    if verbose:
        print(f" --> Dictionnaire de conversion des thématiques : {convert_dict}")
        
    if convert_table:
        # Pour chaque couche, remplacer les ids par les noms
        for layer_id, layer in layers.items():
            thematics = layer.get("thematic", [])
            converted_thematics = []
            for t in thematics:
                if t in convert_dict:
                    converted_thematics.append(convert_dict[t])
                else:
                    if edito and "thematics" in edito:
                        if t in edito["thematics"]:
                            converted_thematics.append(edito["thematics"][t])
                            if verbose:
                                print(f"Thématique '{t}' convertie en '{edito['thematics'][t]}' pour la couche {layer_id} grâce à l'édito")
                    converted_thematics.append(t)
                    if verbose:
                        print(f"Attention : thématique '{t}' non trouvée pour la couche {layer_id}")
            layer["thematic"] = converted_thematics
            if verbose:
                print(f"Couche {layer_id} : thématiques converties -> {layer['thematic']}")
    return layers

def filter_thematic(layers, allowed_thematics=None, verbose=False):
    """
    Filtre les couches en ne gardant que celles qui ont au moins une thématique dans la liste donnée.
    
    Args:
        layers (dict): Dictionnaire des couches à filtrer
        allowed_thematics (list): Liste des thématiques à conserver
    
    Returns:
        dict: Dictionnaire des couches filtrées
    """
        
    if allowed_thematics:
        # Pour chaque couche, remplacer les ids par les noms
        for layer_id, layer in layers.items():
            thematics = layer.get("thematic", [])
            filtered_thematic = []
            print(f"Couche {layer_id} : thématiques avant filtrage -> {thematics}")
            for t in thematics:
                if t in allowed_thematics or t == 'Autres':
                    filtered_thematic.append(t)
                else:
                    if verbose:
                       print(f"Attention : thématique '{t}' exclue pour la couche {layer_id}")
            if len(filtered_thematic) == 0:
                filtered_thematic.append("Autres")
            layer["thematic"] = filtered_thematic
    return layers

from core.utils import get_max_tilematrix
def setZoomConstraint(layers, verbose=False):
    """
    Définit la contrainte de zoom (globalConstraint) pour les couches en fonction de leur échelle maximale.
    Si l'échelle maximale correspond à un niveau de TileMatrix supérieur ou égal à 18, la contrainte est définie sur "noConstraint": True.
    Args:
        layers (dict): Dictionnaire des couches à traiter
    Returns:
        dict: Dictionnaire des couches avec les contraintes de zoom mises à jour   
    """
    for layer_id, layer in layers.items():
        if "globalConstraint" not in layer or "minScaleDenominator" not in layer["globalConstraint"]or "maxScaleDenominator" not in layer["globalConstraint"]:
            continue
        # maxScaleDenominator au lieu du min pour TMS
        if  "TMS" in layer["serviceParams"]["id"]:
            max_zoom = get_max_tilematrix(layer["globalConstraint"]["maxScaleDenominator"], layer["defaultProjection"])
        # minScaleDenominator au lieu du max pour WMTS et WMS
        else:
            if verbose:
                print(f"Calcul du max_zoom pour la couche {layer_id} avec minScaleDenominator {layer['globalConstraint']['minScaleDenominator']} et projection {layer['defaultProjection']}")
            max_zoom = get_max_tilematrix(layer["globalConstraint"]["minScaleDenominator"], layer["defaultProjection"])
        if max_zoom >= 18:
            layer["globalConstraint"].update({"noConstraint": True})
        if verbose:
            print(f"Couche {layer_id} : max_zoom = {max_zoom}")
    return layers