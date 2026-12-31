"""CLI: demo (mock, no key), run (any provider), providers (config check)."""
from __future__ import annotations

import argparse
import sys

from .config import PROVIDERS, load_config
from .providers import get_provider
from .tracing import Tracer
from .workflow import Workflow


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="multi-agent",
                                     description="Provider-agnostic multi-agent workflow")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="run in mock mode (no API key, no network)")
    demo.add_argument("task")
    demo.add_argument("--trace", help="write JSONL trace to this path")

    run = sub.add_parser("run", help="run with a real provider (key from environment)")
    run.add_argument("task")
    run.add_argument("--provider", choices=PROVIDERS, default=None,
                     help="default: $LLM_PROVIDER or mock; claude is the primary target")
    run.add_argument("--context", default="")
    run.add_argument("--trace", help="write JSONL trace to this path")

    sub.add_parser("providers", help="show provider configuration (keys redacted)")

    args = parser.parse_args(argv)

    if args.command == "providers":
        for name in PROVIDERS:
            cfg = load_config(name)
            print(f"{name:<12} model={cfg.redacted()['model']:<24} "
                  f"api_key={cfg.redacted()['api_key']}")
        return 0

    provider_name = "mock" if args.command == "demo" else args.provider
    tracer = Tracer()
    try:
        workflow = Workflow(get_provider(provider_name), tracer)
        result = workflow.run(args.task, getattr(args, "context", ""))
    except (RuntimeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    for title, body in (("PLAN", result.plan), ("RESEARCH", result.research),
                        ("DRAFT", result.draft), ("REVIEW", result.review)):
        print(f"\n== {title} ==\n{body}")
    print(f"\nReview score: {result.review_score:.2f}  revisions: {result.revisions}")
    print("\n== TRACE / COST ==\n" + tracer.summary())
    if args.trace:
        print(f"Trace written to {tracer.write_jsonl(args.trace)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
