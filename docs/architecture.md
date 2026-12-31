# Architecture

```
task ──> Planner ──> Researcher ──> Writer ──> Reviewer ──score >= 0.7──> result
                          │                        │
                     tool call                score < 0.7
                  (allow-listed)                   └──> Writer revises (max 2)
```

Every agent calls the same provider interface:

```python
class Provider(Protocol):
    name: str
    model: str
    def complete(self, system: str, user: str) -> LLMResponse: ...
```

Implementations: `ClaudeProvider` (primary), `OpenAIProvider`,
`AzureOpenAIProvider`, `LocalProvider`, `MockProvider`. Agents, workflow,
and tracing are provider-blind; switching is one environment variable
(`LLM_PROVIDER`) or `--provider`.

Design choices:

- **Standard library only.** No SDK lock-in, nothing to install for demo
  mode, and the HTTP layer is small enough to audit. The transport is
  injectable, which is what makes offline provider tests possible.
- **Bounded revision loop.** A reviewer that never passes cannot spin
  forever or burn unbounded tokens: `max_revisions` caps the loop, and
  every step lands in the trace with its token/cost count.
- **Deterministic mock.** Demo mode and CI exercise the real pipeline —
  agent order, tool parsing, scoring, tracing — with fixed outputs, so a
  green CI run means the orchestration works, not just that imports load.
- **JSONL traces.** One event per step, append-friendly, easy to ship to
  any log pipeline or load with pandas/jq for cost analysis.
