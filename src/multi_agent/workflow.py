"""Sequential multi-agent workflow with a bounded review/revise loop."""
from __future__ import annotations

from .agents import Planner, Researcher, Reviewer, Writer
from .models import WorkflowResult
from .providers import Provider, get_provider
from .tracing import Tracer


class Workflow:
    def __init__(self, provider: Provider | None = None,
                 tracer: Tracer | None = None,
                 score_threshold: float = 0.7, max_revisions: int = 2):
        self.provider = provider or get_provider()
        self.tracer = tracer or Tracer()
        self.score_threshold = score_threshold
        self.max_revisions = max_revisions
        self.planner = Planner(self.provider, self.tracer)
        self.researcher = Researcher(self.provider, self.tracer)
        self.writer = Writer(self.provider, self.tracer)
        self.reviewer = Reviewer(self.provider, self.tracer)

    def run(self, task: str, context: str = "") -> WorkflowResult:
        if not task.strip():
            raise ValueError("task must not be empty")
        ctx = f"\nContext: {context}" if context else ""
        plan = self.planner.run(f"Task: {task}{ctx}").output
        research = self.researcher.run(
            f"Task: {task}\nPlan:\n{plan}{ctx}").output
        draft = self.writer.run(
            f"Task: {task}\nPlan:\n{plan}\nResearch:\n{research}").output

        revisions = 0
        while True:
            review = self.reviewer.run(
                f"Task: {task}\nPlan:\n{plan}\nDraft:\n{draft}").output
            score = Reviewer.parse_score(review)
            if score >= self.score_threshold or revisions >= self.max_revisions:
                break
            revisions += 1
            draft = self.writer.run(
                f"Task: {task}\nPlan:\n{plan}\nResearch:\n{research}\n"
                f"Previous draft:\n{draft}\nReviewer feedback:\n{review}\n"
                "Revise the draft to address the feedback.").output

        return WorkflowResult(task=task, plan=plan, research=research,
                              draft=draft, review=review, review_score=score,
                              revisions=revisions)
