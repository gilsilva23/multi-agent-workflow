# Security notes

- **No secrets in the repo.** API keys are read from environment variables
  only (`.env.example` lists names, never values). `.env` is git-ignored.
  The `providers` command prints whether a key is set, never the key.
- **Demo mode is offline.** The mock provider makes no network calls, so
  trying the project never sends data anywhere and never costs money.
- **Allow-listed tools.** Agents can only call `calculator`, `word_count`,
  and `extract_keywords`. There is no shell, filesystem, or network tool,
  so prompt injection in task/context text cannot escalate into code
  execution. The calculator evaluates an AST and rejects names, calls,
  subscripts, and oversized exponents.
- **Bounded spend.** The revision loop is capped, `max_tokens` is set on
  Claude requests, and every step's token/cost estimate is traced so a
  runaway workflow is visible immediately.
- **Data handling.** With a real provider, the task, plan, research, and
  draft are sent to that provider's API. Do not put secrets or regulated
  data in task/context text unless your provider agreement covers it.
  Traces contain step metadata and tool arguments/results, not full
  prompts, but review them before sharing.
- **Cost figures are estimates** from a placeholder price table in
  `tracing.py`; they are not billing records.
