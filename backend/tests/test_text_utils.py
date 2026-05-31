from unittest import TestCase

from ai_assist_poc.text_utils import TextTargetError, find_unique_target, utf16_code_units


class TextUtilsTests(TestCase):
    def test_find_unique_target(self):
        target = find_unique_target("alpha beta gamma", "beta")

        self.assertEqual(target.start_offset, 6)
        self.assertEqual(target.end_offset, 10)
        self.assertEqual(target.target_text, "beta")

    def test_rejects_missing_target(self):
        with self.assertRaises(TextTargetError) as raised:
            find_unique_target("alpha beta", "delta")

        self.assertEqual(raised.exception.code, "TARGET_NOT_FOUND")

    def test_rejects_ambiguous_target(self):
        with self.assertRaises(TextTargetError) as raised:
            find_unique_target("alpha beta beta", "beta")

        self.assertEqual(raised.exception.code, "TARGET_AMBIGUOUS")

    def test_utf16_code_units_counts_as_google_docs_indices(self):
        self.assertEqual(utf16_code_units("abc"), 3)
        self.assertEqual(utf16_code_units("a😀b"), 4)
