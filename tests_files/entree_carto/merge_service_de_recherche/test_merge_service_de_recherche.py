import sys
import os
from .. import test_setup

import unittest
import json
from unittest.mock import patch
from generator_entree_carto.core import merger
from generator_entree_carto.core.merger import merge_service_de_recherche_infos
from generator_entree_carto.core.requester import searchMtdUrls

class TestMergeServiceDeRecherche(unittest.TestCase):
    """
    Test la fusion du service de recherche avec la configuration issues des GetCapabilities
    """
    @classmethod
    def setUpClass(cls):
        # Charger les fichiers
        base_path = os.path.dirname(__file__)
        with open(os.path.join(base_path, "1_merged_config_5layers.json"), "r", encoding="utf-8") as file:
            cls.merged_config = json.load(file)
        with open(os.path.join(base_path, "service_recherche_with_metadata_urls.json"), "r", encoding="utf-8") as file:
            cls.search_result = json.load(file)
        with open(os.path.join(base_path, "2_search_service_merged.json"), "r", encoding="utf-8") as file:
            cls.excepted_search_merged = json.load(file)
        
        # Appeler la fonction à tester
        cls.search_merged = merge_service_de_recherche_infos(cls.search_result, cls.merged_config)

    def test_add_thematic_from_searchservice(self):
        self.assertEqual(
            len(self.search_merged["layers"]["INRA.CARTE.SOLS$GEOPORTAIL:OGC:WMTS"]["thematic"]),
            len(self.excepted_search_merged["layers"]["INRA.CARTE.SOLS$GEOPORTAIL:OGC:WMTS"]["thematic"])
        )

    def test_no_duplicate_thematic(self):
        self.assertEqual(
            len(self.search_merged["layers"]["hydro_ardennes_pyramide_raster_wmts$GEOPORTAIL:OGC:WMTS"]["thematic"]),
            len(self.excepted_search_merged["layers"]["hydro_ardennes_pyramide_raster_wmts$GEOPORTAIL:OGC:WMTS"]["thematic"])
        )

    def test_merge_getcap_searchservice_thematic(self):
        self.assertIn(
            "NEWinlandWaters",
            self.search_merged["layers"]["hydro_ardennes_pyramide_raster_wmts$GEOPORTAIL:OGC:WMTS"]["thematic"]
        )

    # AJOUTER RESULTET SERVICE DE RECHERCHE AVEC THUMBNAIL
    def test_thumbanil_is_valid(self):
        self.assertEqual(
            self.search_merged["layers"]["adminexpress-kdep-jpb-test-raster_wmts$GEOPORTAIL:OGC:WMTS"]["thumbnail"],
            self.excepted_search_merged["layers"]["adminexpress-kdep-jpb-test-raster_wmts$GEOPORTAIL:OGC:WMTS"]["thumbnail"]
        )


class TestExtraThumbnail(unittest.TestCase):
    def setUp(self):
        self.layer_id = "TEST$GEOPORTAIL:OGC:WMTS"
        self.config = {"layers": {self.layer_id: {"name": "TEST"}}}
        self.result = {
            "layer_name": "TEST",
            "type": "WMTS",
            "metadata_urls": ["https://example.test/metadata"],
        }

    @patch.object(merger, "get_valid_thumbnail_from_mtd", return_value="metadata.png")
    def test_extra_thumbnail_takes_priority_over_metadata(self, metadata_thumbnail):
        self.result["extra"] = {"_search": {"thumbnail": "extra.png"}}

        for metadata in ("metadata.png", None):
            with self.subTest(metadata=metadata):
                metadata_thumbnail.return_value = metadata
                merger.merge_service_de_recherche_infos([self.result], self.config)
                self.assertEqual(self.config["layers"][self.layer_id]["thumbnail"], "extra.png")
        self.assertEqual(metadata_thumbnail.call_count, 2)
        metadata_thumbnail.assert_called_with("https://example.test/metadata", 360, 360, verbose=False)

    @patch.object(merger, "get_valid_thumbnail_from_mtd", return_value="metadata.png")
    def test_missing_extra_thumbnail_keeps_metadata(self, metadata_thumbnail):
        for extra in (None, {}, {"_search": {}}):
            with self.subTest(extra=extra):
                result = dict(self.result)
                if extra is not None:
                    result["extra"] = extra
                layer = {}
                merger.merge_layer_infos(layer, result)
                self.assertEqual(layer["thumbnail"], "metadata.png")

    @patch.object(merger, "get_valid_thumbnail_from_mtd", return_value="metadata.png")
    @patch.object(merger, "get_image_dimensions")
    def test_top_level_thumbnail_only_overrides_extra_when_valid(
        self, image_dimensions, metadata_thumbnail
    ):
        self.result["extra"] = {"_search": {"thumbnail": "extra.png"}}
        self.result["thumbnail"] = "search.png"
        for dimensions, expected in (
            ({"width": 360, "height": 360}, "search.png"),
            ({"width": 361, "height": 360}, "extra.png"),
            ({"width": 360, "height": 361}, "extra.png"),
            (None, "extra.png"),
        ):
            with self.subTest(dimensions=dimensions):
                image_dimensions.return_value = dimensions
                layer = {}
                merger.merge_layer_infos(layer, self.result)
                self.assertEqual(layer["thumbnail"], expected)

    @patch.object(merger, "get_valid_thumbnail_from_mtd", return_value="metadata.png")
    def test_editorial_thumbnail_overrides_extra(self, metadata_thumbnail):
        self.result["extra"] = {"_search": {"thumbnail": "extra.png"}}
        merger.merge_service_de_recherche_infos([self.result], self.config)
        self.assertEqual(self.config["layers"][self.layer_id]["thumbnail"], "extra.png")

        merger.merge_edito(
            {"layers": {self.layer_id: {"thumbnail": "editorial.png"}}},
            self.config,
        )

        self.assertEqual(self.config["layers"][self.layer_id]["thumbnail"], "editorial.png")


if __name__ == '__main__':
    unittest.main()
