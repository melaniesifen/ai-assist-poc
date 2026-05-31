from unittest import TestCase

from ai_assist_poc.google_docs import (
    build_replace_requests,
    extract_google_doc_context,
    google_index_for_flat_offset,
)
from ai_assist_poc.text_utils import find_unique_target


class GoogleDocsMappingTests(TestCase):
    def test_extracts_text_and_maps_google_indices(self):
        context = extract_google_doc_context(
            "doc-1",
            {
                "title": "Test",
                "revisionId": "rev-1",
                "body": {
                    "content": [
                        {
                            "paragraph": {
                                "elements": [
                                    {"startIndex": 1, "textRun": {"content": "Hello "}},
                                    {"startIndex": 7, "textRun": {"content": "world\n"}},
                                ]
                            }
                        }
                    ]
                },
            },
        )

        self.assertEqual(context.text, "Hello world\n")
        self.assertEqual(google_index_for_flat_offset(context, 6), 7)
        self.assertEqual(google_index_for_flat_offset(context, 11), 12)

    def test_build_replace_requests_uses_google_indices_and_hash(self):
        context = extract_google_doc_context(
            "doc-1",
            {
                "title": "Test",
                "revisionId": "rev-1",
                "body": {
                    "content": [
                        {
                            "paragraph": {
                                "elements": [
                                    {"startIndex": 1, "textRun": {"content": "Hello brave world\n"}}
                                ]
                            }
                        }
                    ]
                },
            },
        )
        target = find_unique_target(context.text, "brave")

        requests = build_replace_requests(
            context,
            start_offset=target.start_offset,
            end_offset=target.end_offset,
            original_text_hash=target.original_text_hash,
            replacement_text="curious",
        )

        self.assertEqual(
            requests,
            [
                {"deleteContentRange": {"range": {"startIndex": 7, "endIndex": 12}}},
                {"insertText": {"location": {"index": 7}, "text": "curious"}},
            ],
        )
