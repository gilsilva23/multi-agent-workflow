"""Core data models."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class LLMResponse:
    text: str
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


@dataclass
class AgentResult:
    agent: str
    output: str
    provider: str = ""
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    tool_calls: list[dict] = field(default_factory=list)


@dataclass
class WorkflowResult:
    task: str
    plan: str
    research: str
    draft: str
    review: str
    review_score: float
    revisions: int
    trace_path: str | None = None

    @property
    def final(self) -> str:
        return self.draft
