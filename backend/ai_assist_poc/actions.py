from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from uuid import uuid4

from .text_utils import TextTarget, TextTargetError, find_unique_target


@dataclass
class ProposedAction:
    action_id: str
    status: str
    document_id: str
    document_title: str
    document_revision_id: str | None
    target_text: str
    replacement_text: str
    start_offset: int
    end_offset: int
    original_text_hash: str
    summary: str
    rationale: str
    created_at: str
    applied_at: str | None = None
    conflict_code: str | None = None

    def public_dict(self) -> dict:
        return asdict(self)


class ActionStore:
    def __init__(self) -> None:
        self._actions: dict[str, ProposedAction] = {}

    def create(
        self,
        *,
        document_id: str,
        document_title: str,
        document_revision_id: str | None,
        target: TextTarget,
        replacement_text: str,
        summary: str,
        rationale: str,
    ) -> ProposedAction:
        action = ProposedAction(
            action_id=f"action_{uuid4().hex}",
            status="PROPOSED",
            document_id=document_id,
            document_title=document_title,
            document_revision_id=document_revision_id,
            target_text=target.target_text,
            replacement_text=replacement_text,
            start_offset=target.start_offset,
            end_offset=target.end_offset,
            original_text_hash=target.original_text_hash,
            summary=summary,
            rationale=rationale,
            created_at=_now(),
        )
        self._actions[action.action_id] = action
        return action

    def get(self, action_id: str) -> ProposedAction:
        try:
            return self._actions[action_id]
        except KeyError as error:
            raise KeyError("ACTION_NOT_FOUND") from error

    def approve(self, action_id: str) -> ProposedAction:
        action = self.get(action_id)
        if action.status == "PROPOSED":
            action.status = "APPROVED"
        return action

    def reject(self, action_id: str) -> ProposedAction:
        action = self.get(action_id)
        if action.status in {"PROPOSED", "APPROVED"}:
            action.status = "REJECTED"
        return action

    def mark_conflicted(self, action_id: str, code: str) -> ProposedAction:
        action = self.get(action_id)
        action.status = "CONFLICTED"
        action.conflict_code = code
        return action

    def mark_applied(self, action_id: str) -> ProposedAction:
        action = self.get(action_id)
        action.status = "APPLIED"
        action.applied_at = _now()
        return action


def create_action_from_proposal(
    store: ActionStore,
    *,
    document_id: str,
    document_title: str,
    document_revision_id: str | None,
    document_text: str,
    target_text: str,
    replacement_text: str,
    summary: str,
    rationale: str,
) -> ProposedAction:
    target = find_unique_target(document_text, target_text)
    if not isinstance(replacement_text, str) or len(replacement_text.strip()) == 0:
        raise TextTargetError("REPLACEMENT_EMPTY", "replacementText is required")
    return store.create(
        document_id=document_id,
        document_title=document_title,
        document_revision_id=document_revision_id,
        target=target,
        replacement_text=replacement_text,
        summary=summary,
        rationale=rationale,
    )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
