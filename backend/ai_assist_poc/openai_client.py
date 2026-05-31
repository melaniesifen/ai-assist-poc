from __future__ import annotations

from pydantic import BaseModel, Field

from .config import Settings


class ReplacementProposal(BaseModel):
    summary: str = Field(min_length=1)
    rationale: str = Field(min_length=1)
    targetText: str = Field(min_length=1)
    replacementText: str = Field(min_length=1)


class OpenAIProposalClient:
    def __init__(self, settings: Settings) -> None:
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY_MISSING")
        from openai import OpenAI

        self._client = OpenAI(api_key=settings.openai_api_key)
        self._model = settings.openai_model

    def propose_replacement(self, *, document_text: str, instruction: str) -> ReplacementProposal:
        if not instruction.strip():
            raise ValueError("INSTRUCTION_REQUIRED")
        response = self._client.responses.parse(
            model=self._model,
            input=[
                {
                    "role": "system",
                    "content": (
                        "You propose exactly one safe Google Docs text replacement. "
                        "Return a targetText that is copied verbatim from the document. "
                        "Prefer a targetText that appears once. Do not invent source text."
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        "Instruction:\n"
                        f"{instruction}\n\n"
                        "Google Doc text:\n"
                        f"{document_text}"
                    ),
                },
            ],
            text_format=ReplacementProposal,
        )
        parsed = response.output_parsed
        if parsed is None:
            raise ValueError("OPENAI_EMPTY_STRUCTURED_OUTPUT")
        return parsed
