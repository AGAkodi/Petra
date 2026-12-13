"""Shared answer types for every system (baseline, graph_only, hybrid)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class PathStep:
    kind: str  # "publisher" | "article" | "date" | "passage" | "entity" | ...
    id: str
    label: str = ""


@dataclass
class Source:
    url: str
    title: str
    publisher: str
    date: str
    text: str
    passage_id: str = ""


@dataclass
class Answer:
    text: str
    path: list[PathStep] = field(default_factory=list)
    sources: list[Source] = field(default_factory=list)
    prompt_tokens: int = 0
    completion_tokens: int = 0
    retrieval_ms: float = 0.0
    llm_ms: float = 0.0
    abstained: bool = False

    def to_dict(self) -> dict:
        return asdict(self)
