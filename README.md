# multi-agent-workflow

A provider-agnostic multi-agent workflow in pure Python (standard library
only): **planner → researcher → writer → reviewer**, with allow-listed tool
calling, per-step tracing, and token/cost accounting.

Claude is the primary provider, but the same agents run unchanged on OpenAI,
Azure OpenAI, a local model server, or a deterministic **mock provider** —
so the full pipeline demos and tests with **no API key and no network**.

**By Gil Silva — Cloud Security Engineer, Cybersecurity Consultant**

## Quick start (demo mode, no key)

```bash
PYTHONPATH=src python -m multi_agent demo "Write a launch plan for a security awareness program"
```

```
== PLAN ==
Plan for: Write a launch plan ...
== RESEARCH ==
...
== DRAFT ==
...
== REVIEW ==
Score: 0.9
...
== TRACE / COST ==
planner   mock  in=... out=... $0.000000
...
```

Add `--trace trace.jsonl` to write one JSON event per agent/tool step.

## Run with Claude (primary) or another provider

Keys come from environment variables only — never commit them
(see [`.env.example`](.env.example)).

```bash
export ANTHROPIC_API_KEY=...          # your key, from your shell/secret store
PYTHONPATH=src python -m multi_agent run --provider claude "Draft an incident response checklist"

export LLM_PROVIDER=azure-openai      # or: openai | local | mock
PYTHONPATH=src python -m multi_agent providers   # config check, keys redacted
```

| Provider | Env vars | Notes |
|---|---|---|
| `claude` (primary) | `ANTHROPIC_API_KEY`, optional `CLAUDE_MODEL` | Anthropic Messages API |
| `openai` | `OPENAI_API_KEY`, optional `OPENAI_MODEL`, `OPENAI_BASE_URL` | Chat Completions |
| `azure-openai` | `AZURE_OPENAI_API_KEY`, `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_DEPLOYMENT` | Azure deployment URL |
| `local` | optional `LOCAL_MODEL`, `LOCAL_BASE_URL` | Ollama-style `/api/chat`, no key |
| `mock` | — | Deterministic demo/test mode, $0, offline |

## How it works

- **Agents** (`src/multi_agent/agents.py`) — each agent is a system prompt
  plus the shared provider interface. The reviewer scores the draft 0–1;
  below the threshold (default 0.7) the writer revises, up to a bounded
  number of revisions (default 2) so the loop always terminates.
- **Providers** (`providers.py`) — one `complete(system, user)` interface.
  HTTP via `urllib` through an injectable transport, so tests verify
  request/response shaping for every provider without network or keys.
- **Tools** (`tools.py`) — the researcher may request one allow-listed tool
  (`calculator`, `word_count`, `extract_keywords`). No shell, file, or
  network tools by design: a prompt-injected agent gains nothing dangerous.
  The calculator is an AST evaluator that rejects names and calls.
- **Tracing / cost** (`tracing.py`) — every step records provider, model,
  input/output tokens, estimated USD cost (illustrative price table —
  override it; prices change), and duration, as a console summary and
  optional JSONL.

See [`docs/architecture.md`](docs/architecture.md) and
[`docs/security.md`](docs/security.md).

## Tests

```bash
python -m pytest -q
```

Tests run fully offline against the mock provider and fake transports.
CI (GitHub Actions) runs the suite on Python 3.11–3.13 and smoke-tests
demo mode.

## Honest scope

This is a compact reference implementation of the multi-agent pattern, not
a production agent platform: sequential (not parallel) agents, one tool
call per research step, no persistent memory, and cost figures are
estimates from a placeholder price table. Real-provider runs require your
own key and account; nothing here calls a paid API in demo mode or CI.
