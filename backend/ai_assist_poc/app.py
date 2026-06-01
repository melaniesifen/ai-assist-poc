from __future__ import annotations

import logging

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

from .actions import ActionStore, create_action_from_proposal
from .config import get_settings
from .google_docs import GoogleDocsClient
from .google_oauth import GoogleOAuthManager
from .openai_client import OpenAIProposalClient
from .text_utils import TextTargetError

settings = get_settings()
oauth = GoogleOAuthManager(settings)
actions = ActionStore()
logger = logging.getLogger("ai_assist_poc")

app = FastAPI(title="AI Assist POC", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://localhost:5179", "http://127.0.0.1:5179"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class DocumentReadRequest(BaseModel):
    documentId: str = Field(min_length=1)


class ProposalRequest(BaseModel):
    documentId: str = Field(min_length=1)
    instruction: str = Field(min_length=1)


class ApplyRequest(BaseModel):
    idempotencyKey: str = Field(min_length=1)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "googleConnected": oauth.connected}


@app.get("/auth/google/status")
def google_status() -> dict:
    return {"connected": oauth.connected}


@app.get("/auth/google/start")
def google_start() -> dict:
    try:
        return {"authUrl": oauth.start()}
    except ValueError as error:
        raise _bad_request(str(error)) from error


@app.get("/auth/google/callback")
def google_callback(request: Request, state: str) -> RedirectResponse:
    try:
        oauth.finish(state=state, authorization_response=str(request.url))
    except ValueError as error:
        return RedirectResponse(f"{settings.frontend_origin}?oauth=error&code={str(error)}")
    return RedirectResponse(f"{settings.frontend_origin}?oauth=connected")


@app.post("/documents/read")
def read_document(input_: DocumentReadRequest) -> dict:
    context = _get_document_or_error(input_.documentId)
    return _public_context(context)


@app.post("/assistant/propose")
def propose(input_: ProposalRequest) -> dict:
    context = _get_document_or_error(input_.documentId)
    try:
        proposal = OpenAIProposalClient(settings).propose_replacement(
            document_text=context.text,
            instruction=input_.instruction,
        )
        action = create_action_from_proposal(
            actions,
            document_id=context.document_id,
            document_title=context.title,
            document_revision_id=context.revision_id,
            document_text=context.text,
            target_text=proposal.targetText,
            replacement_text=proposal.replacementText,
            summary=proposal.summary,
            rationale=proposal.rationale,
        )
    except TextTargetError as error:
        raise _conflict(error.code, str(error)) from error
    except ValueError as error:
        raise _bad_request(str(error)) from error
    return {"document": _public_context(context), "action": action.public_dict()}


@app.get("/actions/{action_id}")
def get_action(action_id: str) -> dict:
    return {"action": _get_action(action_id).public_dict()}


@app.post("/actions/{action_id}/approve")
def approve_action(action_id: str) -> dict:
    return {"action": _get_action_or_404(lambda: actions.approve(action_id)).public_dict()}


@app.post("/actions/{action_id}/reject")
def reject_action(action_id: str) -> dict:
    return {"action": _get_action_or_404(lambda: actions.reject(action_id)).public_dict()}


@app.post("/actions/{action_id}/apply")
def apply_action(action_id: str, input_: ApplyRequest) -> dict:
    action = _get_action(action_id)
    if action.status == "APPLIED":
        return {"action": action.public_dict()}
    if action.status != "APPROVED":
        raise _conflict("ACTION_NOT_APPROVED", "Action must be approved before apply")

    client = _docs_client()
    latest = _get_document_or_error(action.document_id, client=client)
    try:
        client.apply_replace(
            latest,
            start_offset=action.start_offset,
            end_offset=action.end_offset,
            original_text_hash=action.original_text_hash,
            replacement_text=action.replacement_text,
        )
    except TextTargetError as error:
        conflicted = actions.mark_conflicted(action_id, error.code)
        return {"action": conflicted.public_dict()}

    applied = actions.mark_applied(action_id)
    return {"action": applied.public_dict()}


def _docs_client() -> GoogleDocsClient:
    try:
        return GoogleDocsClient(oauth.credentials())
    except ValueError as error:
        raise _bad_request(str(error)) from error


def _get_document_or_error(document_id: str, *, client: GoogleDocsClient | None = None):
    try:
        return (client or _docs_client()).get_document(document_id)
    except Exception as error:
        status = getattr(error, "status_code", getattr(getattr(error, "resp", None), "status", None))
        reason = getattr(error, "reason", None)
        logger.warning(
            "Google document read failed: errorClass=%s status=%s reason=%s",
            error.__class__.__name__,
            status,
            reason,
        )
        raise _dependency_error("GOOGLE_DOC_READ_FAILED") from error


def _public_context(context) -> dict:
    return {
        "documentId": context.document_id,
        "title": context.title,
        "revisionId": context.revision_id,
        "text": context.text,
        "contentBytes": len(context.text.encode("utf-8")),
    }


def _get_action(action_id: str):
    return _get_action_or_404(lambda: actions.get(action_id))


def _get_action_or_404(load):
    try:
        return load()
    except KeyError as error:
        raise HTTPException(status_code=404, detail={"code": "ACTION_NOT_FOUND"}) from error


def _bad_request(code: str) -> HTTPException:
    return HTTPException(status_code=400, detail={"code": code})


def _conflict(code: str, message: str) -> HTTPException:
    return HTTPException(status_code=409, detail={"code": code, "message": message})


def _dependency_error(code: str) -> HTTPException:
    return HTTPException(status_code=502, detail={"code": code})
