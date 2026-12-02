"""Provider interface. The core never imports a vendor module."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..config import Question


@dataclass
class Answer:
    p_yes: float | None = None
    model_resolved: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    answer: dict | None = None          # the one answer object for our question, nothing else
    error: dict | None = None           # {"kind": ..., "status": ...}; never a body or case text
    attempts: int = 1
    response_keys: list[str] | None = None
    request_id: str | None = None       # x-typesafe-request-id header, useful when asking the vendor about a call


class Provider(Protocol):
    name: str
    price_per_input_token: float

    def ask(self, text: str, question: Question) -> Answer: ...
