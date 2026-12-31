import json

import pytest

from multi_agent import Tracer, Workflow, get_provider
from multi_agent.agents import Researcher, Reviewer
from multi_agent.models import LLMResponse


def test_demo_workflow_end_to_end():
    tracer = Tracer()
    result = Workflow(get_provider("mock"), tracer).run("Write a launch plan")
    assert "Plan for" in result.plan
    assert result.draft.startswith("# Write a launch plan")
    assert result.review_score == pytest.approx(0.9)
    assert result.revisions == 0
    steps = [e.step for e in tracer.events]
    assert steps == ["planner", "researcher", "writer", "reviewer"]
    assert tracer.total_cost_usd == 0.0  # mock is free
    assert tracer.total_tokens > 0


def test_empty_task_rejected():
    with pytest.raises(ValueError):
        Workflow(get_provider("mock")).run("   ")


def test_trace_jsonl(tmp_path):
    tracer = Tracer()
    Workflow(get_provider("mock"), tracer).run("Summarize onboarding")
    path = tracer.write_jsonl(tmp_path / "trace.jsonl")
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(rows) == 4
    assert all("cost_usd" in r and "duration_ms" in r for r in rows)


class _LowScoreProvider:
    name, model = "mock", "stub"

    def __init__(self):
        self.calls = 0

    def complete(self, system, user):
        self.calls += 1
        if system.startswith("Reviewer"):
            return LLMResponse("Score: 0.2\nNeeds work.", "mock", "stub", 1, 1)
        return LLMResponse("draft text", "mock", "stub", 1, 1)


def test_revision_loop_is_bounded():
    result = Workflow(_LowScoreProvider(), max_revisions=2).run("Task")
    assert result.revisions == 2
    assert result.review_score == pytest.approx(0.2)


@pytest.mark.parametrize("text,expected", [
    ("Score: 0.85\nok", 0.85), ("score: 1", 1.0),
    ("Score: 7", 1.0), ("no score here", 0.0),
])
def test_parse_score(text, expected):
    assert Reviewer.parse_score(text) == pytest.approx(expected)


class _ToolProvider:
    name, model = "mock", "stub"

    def complete(self, system, user):
        return LLMResponse("Notes.\nTOOL: calculator(6*7)", "mock", "stub", 1, 1)


def test_researcher_tool_call():
    result = Researcher(_ToolProvider()).run("Task: math")
    assert result.tool_calls == [
        {"tool": "calculator", "argument": "6*7", "result": "42.0"}]
    assert "42.0" in result.output
