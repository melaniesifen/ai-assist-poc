from unittest import TestCase

from fastapi.testclient import TestClient

from ai_assist_poc import app as app_module
from ai_assist_poc.actions import ActionStore, create_action_from_proposal
from ai_assist_poc.google_docs import build_replace_requests, extract_google_doc_context
from ai_assist_poc.google_oauth import _allow_local_http_oauth


class FakeDocsClient:
    def __init__(self, text):
        self.context = extract_google_doc_context(
            "doc-1",
            {
                "title": "Doc",
                "revisionId": "rev-2",
                "body": {
                    "content": [
                        {
                            "paragraph": {
                                "elements": [
                                    {"startIndex": 1, "textRun": {"content": text}},
                                ]
                            }
                        }
                    ]
                },
            },
        )

    def get_document(self, document_id):
        return self.context

    def apply_replace(self, *args, **kwargs):
        build_replace_requests(args[0], **kwargs)
        return {"ok": True}


class FailingDocsClient:
    def get_document(self, document_id):
        raise RuntimeError("provider failure")


class AppApplyTests(TestCase):
    def setUp(self):
        self.original_actions = app_module.actions
        self.original_docs_client = app_module._docs_client
        app_module.actions = ActionStore()
        self.client = TestClient(app_module.app)

    def tearDown(self):
        app_module.actions = self.original_actions
        app_module._docs_client = self.original_docs_client

    def test_apply_before_approval_is_blocked(self):
        action = create_action_from_proposal(
            app_module.actions,
            document_id="doc-1",
            document_title="Doc",
            document_revision_id="rev-1",
            document_text="Replace this sentence.",
            target_text="this sentence",
            replacement_text="that sentence",
            summary="Replace text",
            rationale="Exercise approval gate.",
        )

        response = self.client.post(
            f"/actions/{action.action_id}/apply",
            json={"idempotencyKey": "apply-1"},
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"]["code"], "ACTION_NOT_APPROVED")

    def test_stale_target_marks_conflicted_without_apply(self):
        action = create_action_from_proposal(
            app_module.actions,
            document_id="doc-1",
            document_title="Doc",
            document_revision_id="rev-1",
            document_text="Replace this sentence.",
            target_text="this sentence",
            replacement_text="that sentence",
            summary="Replace text",
            rationale="Exercise stale target gate.",
        )
        app_module.actions.approve(action.action_id)
        app_module._docs_client = lambda: FakeDocsClient("Replace something else.")

        response = self.client.post(
            f"/actions/{action.action_id}/apply",
            json={"idempotencyKey": "apply-1"},
        )

        self.assertEqual(response.status_code, 200)
        body = response.json()["action"]
        self.assertEqual(body["status"], "CONFLICTED")
        self.assertEqual(body["conflict_code"], "TARGET_HASH_MISMATCH")

    def test_document_read_failures_return_safe_dependency_error(self):
        app_module._docs_client = lambda: FailingDocsClient()

        response = self.client.post("/documents/read", json={"documentId": "doc-1"})

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["detail"]["code"], "GOOGLE_DOC_READ_FAILED")


class GoogleOAuthLocalTransportTests(TestCase):
    def test_allows_localhost_http_redirect_for_local_poc(self):
        _allow_local_http_oauth("http://localhost:8787/auth/google/callback")

        import os

        self.assertEqual(os.environ["OAUTHLIB_INSECURE_TRANSPORT"], "1")
