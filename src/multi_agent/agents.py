"""Planner / researcher / writer / reviewer agents over any provider."""
from __future__ import annotations

import re
import time

from .models import AgentResult
from .providers import Provider
from .tools import ToolRegistry
from .tracing import Tracer


class Agent:
    name = "agent"
    system = "You are a helpful agent."

    def __init__(self, provider: Provider, tracer: Tracer | None = None):
        self.provider = provider
        self.tracer = tracer

    def run(self, user: str) -> AgentResult:
        start = time.perf_counter()
        resp = self.provider.complete(self.system, user)
        if self.tracer:
            self.tracer.record(
                self.name, provider=resp.provider, model=resp.model,
                input_tokens=resp.input_tokens, output_tokens=resp.output_tokens,
                duration_ms=(time.perf_counter() - start) * 1000)
        return AgentResult(self.name, resp.text, resp.provider, resp.model,
                           resp.input_tokens, resp.output_tokens)


class Planner(Agent):
    name = "planner"
    system = ("Planner: break the task into a short numbered plan. "
              "State goal, audience, steps, and risks. Be concise.")


class Researcher(Agent):
    name = "researcher"
    system = ("Researcher: gather the key facts, considerations, and trade-offs "
              "needed to execute the plan. Flag anything unverified. You may "
              "request one tool by ending with a line: TOOL: <name>(<argument>)")

    def __init__(self, provider: Provider, tracer: Tracer | None = None,
                 tools: ToolRegistry | None = None):
        super().__init__(provider, tracer)
        self.tools = tools or ToolRegistry()

    def run(self, user: str) -> AgentResult:
        result = super().run(user)
        match = re.search(r"TOOL:\s*(\w+)\((.*)\)\s*$", result.output, re.M)
        if match:
            name, arg = match.group(1), match.group(2)
            try:
                value = self.tools.call(name, arg)
            except Exception as exc:  # tool errors are data for the agent, not crashes
                value = f"error: {exc}"
            result.tool_calls.append({"tool": name, "argument": arg, "result": value})
            result.output += f"\n[tool {name}({arg}) -> {value}]"
            if self.tracer:
                self.tracer.record(f"tool:{name}", detail=f"{arg} -> {value}"[:200])
        return result


class Writer(Agent):
    name = "writer"
    system = ("Writer: produce the deliverable from the plan and research notes. "
              "Clear structure, no unsupported claims, concrete next steps.")


class Reviewer(Agent):
    name = "reviewer"
    system = ("Reviewer: check the draft against the task and plan. Reply with "
              "'Score: <0.0-1.0>' on the first line, then brief findings.")

    @staticmethod
    def parse_score(text: str) -> float:
        match = re.search(r"score:\s*([0-9]*\.?[0-9]+)", text, re.I)
        if not match:
            return 0.0
        return max(0.0, min(1.0, float(match.group(1))))
