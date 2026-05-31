from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .text_utils import TextTargetError, hash_text, utf16_code_units


DOCS_SCOPE = "https://www.googleapis.com/auth/documents"


@dataclass(frozen=True)
class TextSegment:
    text: str
    flat_start: int
    flat_end: int
    google_start_index: int


@dataclass(frozen=True)
class GoogleDocumentContext:
    document_id: str
    title: str
    revision_id: str | None
    text: str
    segments: tuple[TextSegment, ...]


def extract_google_doc_context(document_id: str, document: dict[str, Any]) -> GoogleDocumentContext:
    parts: list[str] = []
    segments: list[TextSegment] = []
    flat_offset = 0
    for block in (document.get("body") or {}).get("content") or []:
        paragraph = block.get("paragraph") if isinstance(block, dict) else None
        for element in (paragraph or {}).get("elements") or []:
            text_run = (element or {}).get("textRun") or {}
            content = text_run.get("content")
            start_index = element.get("startIndex")
            if not isinstance(content, str) or not isinstance(start_index, int):
                continue
            parts.append(content)
            next_offset = flat_offset + len(content)
            segments.append(
                TextSegment(
                    text=content,
                    flat_start=flat_offset,
                    flat_end=next_offset,
                    google_start_index=start_index,
                )
            )
            flat_offset = next_offset

    return GoogleDocumentContext(
        document_id=document_id,
        title=document.get("title") or "Untitled Google Doc",
        revision_id=document.get("revisionId"),
        text="".join(parts),
        segments=tuple(segments),
    )


def google_index_for_flat_offset(context: GoogleDocumentContext, flat_offset: int) -> int:
    for segment in context.segments:
        if segment.flat_start <= flat_offset <= segment.flat_end:
            within = flat_offset - segment.flat_start
            return segment.google_start_index + utf16_code_units(segment.text[:within])
    if flat_offset == len(context.text) and context.segments:
        last = context.segments[-1]
        return last.google_start_index + utf16_code_units(last.text)
    raise TextTargetError("TARGET_INDEX_UNRESOLVED", "targetText index does not resolve in Google Doc")


def build_replace_requests(
    context: GoogleDocumentContext,
    *,
    start_offset: int,
    end_offset: int,
    original_text_hash: str,
    replacement_text: str,
) -> list[dict[str, Any]]:
    current_text = context.text[start_offset:end_offset]
    if hash_text(current_text) != original_text_hash:
        raise TextTargetError("TARGET_HASH_MISMATCH", "targetText no longer matches the original hash")
    start_index = google_index_for_flat_offset(context, start_offset)
    end_index = google_index_for_flat_offset(context, end_offset)
    return [
        {"deleteContentRange": {"range": {"startIndex": start_index, "endIndex": end_index}}},
        {"insertText": {"location": {"index": start_index}, "text": replacement_text}},
    ]


class GoogleDocsClient:
    def __init__(self, credentials: Any) -> None:
        from googleapiclient.discovery import build

        self._docs = build("docs", "v1", credentials=credentials, cache_discovery=False)

    def get_document(self, document_id: str) -> GoogleDocumentContext:
        document = self._docs.documents().get(documentId=document_id).execute()
        return extract_google_doc_context(document_id, document)

    def apply_replace(
        self,
        context: GoogleDocumentContext,
        *,
        start_offset: int,
        end_offset: int,
        original_text_hash: str,
        replacement_text: str,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {
            "requests": build_replace_requests(
                context,
                start_offset=start_offset,
                end_offset=end_offset,
                original_text_hash=original_text_hash,
                replacement_text=replacement_text,
            )
        }
        if context.revision_id:
            body["writeControl"] = {"requiredRevisionId": context.revision_id}
        return self._docs.documents().batchUpdate(documentId=context.document_id, body=body).execute()
