"""Tracing and cost accounting: one JSONL event per agent/tool step."""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

# Illustrative USD per 1M tokens (input, output). Override per deployment;
# prices change, so treat these as placeholders, not billing truth.
DEFAULT_PRICES: dict[str, tuple[float, float]] = {
    "mock": (0.0, 0.0),
    "local": (0.0, 0.0),
    "claude": (3.0, 15.0),
    "openai": (2.5, 10.0),
    "azure-openai": (2.5, 10.0),
}


@dataclass
class TraceEvent:
    step: str
    provider: str = ""
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    duration_ms: float = 0.0
    detail: str = ""
    ts: float = field(default_factory=time.time)


class Tracer:
    def __init__(self, prices: dict[str, tuple[float, float]] | None = None) -> None:
        self.events: list[TraceEvent] = []
        self.prices = prices or DEFAULT_PRICES

    def cost(self, provider: str, input_tokens: int, output_tokens: int) -> float:
        pin, pout = self.prices.get(provider, (0.0, 0.0))
        return round((input_tokens * pin + output_tokens * pout) / 1_000_000, 6)

    def record(self, step: str, *, provider: str = "", model: str = "",
               input_tokens: int = 0, output_tokens: int = 0,
               duration_ms: float = 0.0, detail: str = "") -> TraceEvent:
        event = TraceEvent(
            step=step, provider=provider, model=model,
            input_tokens=input_tokens, output_tokens=output_tokens,
            cost_usd=self.cost(provider, input_tokens, output_tokens),
            duration_ms=round(duration_ms, 2), detail=detail,
        )
        self.events.append(event)
        return event

    @property
    def total_cost_usd(self) -> float:
        return round(sum(e.cost_usd for e in self.events), 6)

    @property
    def total_tokens(self) -> int:
        return sum(e.input_tokens + e.output_tokens for e in self.events)

    def summary(self) -> str:
        lines = [f"{e.step:<22} {e.provider or '-':<12} in={e.input_tokens:<6} "
                 f"out={e.output_tokens:<6} ${e.cost_usd:.6f}  {e.duration_ms:.1f}ms"
                 for e in self.events]
        lines.append(f"{'TOTAL':<22} {'':<12} tokens={self.total_tokens:<6} "
                     f"${self.total_cost_usd:.6f}")
        return "\n".join(lines)

    def write_jsonl(self, path: str | Path) -> Path:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("".join(json.dumps(asdict(e)) + "\n" for e in self.events),
                     encoding="utf-8")
        return p
