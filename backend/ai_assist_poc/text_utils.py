from __future__ import annotations

import hashlib
from dataclasses import dataclass


class TextTargetError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class TextTarget:
    start_offset: int
    end_offset: int
    target_text: str
    original_text_hash: str


def hash_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def utf16_code_units(value: str) -> int:
    return len(value.encode("utf-16-le")) // 2


def find_unique_target(document_text: str, target_text: str) -> TextTarget:
    if not isinstance(target_text, str) or len(target_text.strip()) == 0:
        raise TextTargetError("TARGET_EMPTY", "targetText is required")
    first = document_text.find(target_text)
    if first < 0:
        raise TextTargetError("TARGET_NOT_FOUND", "targetText was not found in the document")
    second = document_text.find(target_text, first + len(target_text))
    if second >= 0:
        raise TextTargetError("TARGET_AMBIGUOUS", "targetText appears more than once")
    return TextTarget(
        start_offset=first,
        end_offset=first + len(target_text),
        target_text=target_text,
        original_text_hash=hash_text(target_text),
    )
