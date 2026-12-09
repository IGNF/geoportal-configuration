import sys
import os
from .. import test_setup

import unittest
import json
from generator_entree_carto.core.post_processes import filter_layers

class TestMergeServiceDeRecherche(unittest.TestCase):
    """
    Test la fusion du service de recherche avec la configuration issues des GetCapabilities
    """
    @classmethod
    def setUpClass(cls):
        # Charger les fichiers
        base_path = os.path.dirname(__file__)
        with open(os.path.join(base_path, "edito_merged_post_process.json"), "r", encoding="utf-8") as file:
            cls.config = json.load(file)
        # Appeler la fonction à tester
        cls.filtered_config = filter_layers(cls.config["layers"])

    def test_remove_service_param(self):
        self.assertEqual(len(self.filtered_config), 3)

    def test_excludes_wmts_with_only_bil32_format(self):
        layers = {
            "wmts_bil32": {
                "serviceParams": {"id": "OGC:WMTS"},
                "formats": [{"name": "image/x-bil;bits=32"}],
            },
            "wmts_multiple_formats": {
                "serviceParams": {"id": "OGC:WMTS"},
                "formats": [
                    {"name": "image/png"},
                    {"name": "image/x-bil;bits=32"},
                ],
            },
            "wms_bil32": {
                "serviceParams": {"id": "OGC:WMS"},
                "formats": [{"name": "image/x-bil;bits=32"}],
            },
        }

        filtered_layers = filter_layers(layers)

        self.assertNotIn("wmts_bil32", filtered_layers)
        self.assertIn("wmts_multiple_formats", filtered_layers)
        self.assertIn("wms_bil32", filtered_layers)

    def test_selects_first_non_normal_style_for_wms_bil32_png_layers(self):
        layers = {
            "lidar": {
                "serviceParams": {"id": "OGC:WMS"},
                "formats": [
                    {"name": "image/png"},
                    {"name": "image/x-bil;bits=32"},
                ],
                "styles": [
                    {"name": "normal", "title": "Données brutes"},
                    {"name": "hypso", "title": "Teinte hypsométrique"},
                ],
            },
            "ordered_styles": {
                "serviceParams": {"id": "OGC:WMS"},
                "formats": [
                    {"name": "image/png"},
                    {"name": "image/x-bil;bits=32"},
                ],
                "styles": [
                    {"name": "BDORTHOHISTORIQUE"},
                    {"name": "normal"},
                    {"name": "BDORTHOHISTORIQUEEXTRACTION"},
                ],
            },
            "other_formats": {
                "serviceParams": {"id": "OGC:WMS"},
                "formats": [{"name": "image/png"}],
                "styles": [
                    {"name": "normal"},
                    {"name": "hypso"},
                ],
            },
        }

        filtered_layers = filter_layers(layers)

        self.assertEqual(
            [style["current"] for style in filtered_layers["lidar"]["styles"]],
            [False, True],
        )
        self.assertEqual(
            [style["current"] for style in filtered_layers["ordered_styles"]["styles"]],
            [True, False, False],
        )
        self.assertTrue(
            all("current" not in style for style in filtered_layers["other_formats"]["styles"])
        )

if __name__ == '__main__':
    unittest.main()
