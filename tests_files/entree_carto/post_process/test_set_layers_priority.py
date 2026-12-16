from .. import test_setup

import unittest
from generator_entree_carto.core.post_processes import set_layers_priority

THUMB = "https://example.org/vignette.png"
MTD = ["https://example.org/fiche"]
DESC = "Une description"


class TestSetLayersPriority(unittest.TestCase):
    """
    Teste le calcul du champ priority des couches
    """
    def priority_of(self, layer):
        return set_layers_priority({"L": layer})["L"]["priority"]

    def test_edito_priority_is_kept(self):
        self.assertEqual(self.priority_of({"priority": 2, "thumbnail": THUMB}), 2)

    def test_edito_priority_wins_over_base(self):
        self.assertEqual(self.priority_of({"priority": 0, "base": True}), 0)

    def test_base_layer(self):
        self.assertEqual(self.priority_of({"base": True}), 1)

    def test_base_wins_over_full_metadata(self):
        layer = {"base": True, "thumbnail": THUMB, "metadata_urls": MTD, "description": DESC}
        self.assertEqual(self.priority_of(layer), 1)

    def test_thumbnail_metadata_and_description(self):
        layer = {"base": False, "thumbnail": THUMB, "metadata_urls": MTD, "description": DESC}
        self.assertEqual(self.priority_of(layer), 3)

    def test_empty_description(self):
        layer = {"base": False, "thumbnail": THUMB, "metadata_urls": MTD, "description": "  "}
        self.assertEqual(self.priority_of(layer), 4)

    def test_thumbnail_only(self):
        self.assertEqual(self.priority_of({"base": False, "thumbnail": THUMB, "metadata_urls": []}), 4)

    def test_metadata_urls_only(self):
        self.assertEqual(self.priority_of({"base": False, "thumbnail": "", "metadata_urls": MTD}), 4)

    def test_nothing(self):
        layer = {"base": False, "thumbnail": "", "metadata_urls": [""], "description": DESC}
        self.assertEqual(self.priority_of(layer), 0)


if __name__ == '__main__':
    unittest.main()
