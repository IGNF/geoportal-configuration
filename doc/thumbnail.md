# Les imagettes

## Quels sont les caracteristiques des imagettes ou vignettes ou thumbnail ?

Dans le fichier `thumbnail.py`, les caractéristiques attendues pour une imagette (thumbnail) sont :

- Largeur maximale : `max_width` (360 px lors de la génération d'entrée carto)
- Hauteur maximale : `max_height` (360 px lors de la génération d'entrée carto)
- Formats supportés : PNG, GIF, JPEG, WebP
- L’image doit être accessible via une URL extraite des métadonnées (balise `graphicOverview`)
- L’image est considérée valide si :  
  - Sa largeur ≤ `max_width`
  - Sa hauteur ≤ `max_height`

La fonction `get_valid_thumbnail_from_mtd` retourne l’URL de la première image respectant ces critères, sinon `None`.  
La détection du format et des dimensions se fait automatiquement via la fonction `get_image_dimensions`.

Dans un résultat du service de recherche, `extra._search.thumbnail`, s'il est
présent, remplace la vignette des métadonnées sans contrôle de dimensions.
Un `thumbnail` valide à la racine du résultat prend ensuite priorité. Une
vignette non vide dans `layers[identifiant_de_couche].thumbnail` de l'édito les
remplace enfin, sans contrôle de dimensions à cette étape.
Enfin, `extractor-thumbnails/thumbnails.py` ne complète que les vignettes encore
vides avec des images locales. Voir le [workflow de génération](entreeCarto-config-file.md).

## y'a t il aussi une notion de taille ?

Non, dans le code fourni, il n’y a pas de vérification explicite sur la taille (en octets) de l’image, uniquement sur ses dimensions (largeur et hauteur en pixels).

La taille maximale téléchargée pour l’analyse dépend du format (par exemple, 100 à 16384 octets), mais ce n’est qu’une limite technique pour lire les dimensions, pas un critère de sélection de la vignette.  
Donc :  
  La sélection se fait uniquement sur la largeur et la hauteur (en pixels), pas sur le poids (en Ko/Mo) de l’image.