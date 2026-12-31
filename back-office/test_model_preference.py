import unittest
from chatgpt_runtime import preferred_model

class ModelPreferenceTests(unittest.TestCase):
    def test_verified_catalog_selection(self):
        self.assertEqual(preferred_model([{"display_name":"GPT 6.2 Sol Medium","slug":"provider-id"}]), "provider-id")
    def test_no_unsupported_guess(self):
        self.assertEqual(preferred_model([{"display_name":"GPT 6.3 Astra","slug":"other"}]), "")
    def test_ambiguous_match(self):
        self.assertEqual(preferred_model([{"display_name":"GPT 6.2 Sol Medium","slug":"one"},{"display_name":"GPT 6.2 Sol Medium","slug":"two"}]), "")
