import pytest

from multi_agent.tools import ToolRegistry, calculator, extract_keywords
from multi_agent.tracing import Tracer


def test_calculator_arithmetic():
    assert calculator("(2 + 3) * 4") == "20.0"
    assert calculator("-5 + 2") == "-3.0"


@pytest.mark.parametrize("expr", [
    "__import__('os')", "open('x')", "x + 1", "2 ** 99", "[1,2][0]",
])
def test_calculator_rejects_code(expr):
    with pytest.raises((ValueError, SyntaxError)):
        calculator(expr)


def test_tool_registry_allowlist():
    reg = ToolRegistry()
    assert reg.call("word_count", "one two three") == "3"
    with pytest.raises(KeyError, match="not allow-listed"):
        reg.call("shell", "ls")


def test_extract_keywords():
    out = extract_keywords("cloud cloud security security security azure")
    assert out.split(", ")[0] == "security"


def test_cost_accounting():
    tracer = Tracer()
    event = tracer.record("planner", provider="claude",
                          input_tokens=1_000_000, output_tokens=1_000_000)
    assert event.cost_usd == pytest.approx(18.0)
    assert tracer.total_tokens == 2_000_000
    assert "TOTAL" in tracer.summary()
