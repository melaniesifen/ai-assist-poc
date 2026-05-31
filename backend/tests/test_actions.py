from unittest import TestCase

from ai_assist_poc.actions import ActionStore, create_action_from_proposal
from ai_assist_poc.text_utils import TextTargetError


class ActionTests(TestCase):
    def test_create_action_from_valid_proposal(self):
        store = ActionStore()

        action = create_action_from_proposal(
            store,
            document_id="doc-1",
            document_title="Doc",
            document_revision_id="rev-1",
            document_text="The first draft needs focus.",
            target_text="first draft",
            replacement_text="opening section",
            summary="Tighten wording",
            rationale="The replacement is clearer.",
        )

        self.assertEqual(action.status, "PROPOSED")
        self.assertEqual(store.approve(action.action_id).status, "APPROVED")
        self.assertEqual(store.mark_applied(action.action_id).status, "APPLIED")

    def test_rejects_ambiguous_proposal_target(self):
        with self.assertRaises(TextTargetError) as raised:
            create_action_from_proposal(
                ActionStore(),
                document_id="doc-1",
                document_title="Doc",
                document_revision_id="rev-1",
                document_text="repeat repeat",
                target_text="repeat",
                replacement_text="once",
                summary="Fix repetition",
                rationale="Avoid duplicate target.",
            )

        self.assertEqual(raised.exception.code, "TARGET_AMBIGUOUS")
