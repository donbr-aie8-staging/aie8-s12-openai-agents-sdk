"""
Open Deep Research — Agents SDK Equivalent

This module mirrors the LangGraph-based Open Deep Research (ODR) flow
using the OpenAI Agents SDK primitives you already use in your repo.

Phases (aligned with ODR blog/README):
  1) Scope/Plan  -> PlannerAgent (produces WebSearchPlan)
  2) Research    -> SearchAgent (tool-driven web search, concurrent)
  3) Compress    -> CompressorAgent (optional: clusters & dedupes)
  4) Write       -> WriterAgent (generates Markdown report)

Production features baked in:
  - Typed I/O (Pydantic) for every hop
  - Timeouts + retries with jitter
  - Bounded concurrency (Semaphore)
  - Streaming feedback (rich-friendly hook)
  - Trace/Span integration for OpenAI Traces

Drop-in usage:
    python odr_agents_equivalent_openai_agents_sdk.py "your topic here"

Requires:
    pip install openai-agents rich pydantic

Environment:
    OPENAI_API_KEY, TAVILY_API_KEY (if your WebSearchTool needs it)
"""
from __future__ import annotations

# stdlib
import asyncio
import os
import sys
import time
import random
from typing import Any, Iterable, Sequence, Optional

# third-party
from pydantic import BaseModel, Field
from rich.console import Console
from rich.live import Live
from rich.spinner import Spinner
from rich.console import Group

# local (OpenAI Agents SDK-compatible helpers)
try:
    from agents import Agent, Runner, WebSearchTool, custom_span, gen_trace_id, trace
    from agents.model_settings import ModelSettings
except Exception as e:  # pragma: no cover
    raise RuntimeError(
        "This module expects your existing 'agents' package (Agent/Runner/WebSearchTool/trace)."
    ) from e

# =====================
# Schemas (typed I/O)
# =====================
class ResearchBrief(BaseModel):
    """Compact brief used as the north star for downstream phases."""
    topic: str
    objectives: list[str]
    constraints: list[str] = Field(default_factory=list)

class WebSearchItem(BaseModel):
    """A single search to execute and why it matters."""
    query: str
    reason: str

class WebSearchPlan(BaseModel):
    """Set of searches produced by the planner."""
    searches: list[WebSearchItem]

class Finding(BaseModel):
    """Normalized research finding."""
    title: str
    url: Optional[str] = None
    summary: str
    evidence: list[str] = Field(default_factory=list)

class CompressedFindings(BaseModel):
    """Post-processed findings for de-duplication and structure."""
    clusters: list[list[Finding]]
    key_points: list[str]

class ReportData(BaseModel):
    short_summary: str
    markdown_report: str
    follow_up_questions: list[str]

# ================
# Prompts
# ================
PLANNER_PROMPT = (
    "You are a research planner. Given a topic and goals, produce 8-16 targeted web searches. "
    "Each search MUST include a short reason. Prefer high-signal primary sources."
)

SEARCH_PROMPT = (
    "You are a web research agent. For the given search term, browse using the provided tool, "
    "then return a concise finding: title, link (if any), and a 3-6 sentence summary with key evidence."
)

COMPRESS_PROMPT = (
    "You are a research compressor. Group similar findings, extract non-duplicative key points, "
    "and return clusters with canonicalized summaries."
)

WRITER_PROMPT = (
    "You are a senior analyst. Compose a well-structured Markdown report from compressed findings. "
    "Include an executive short summary (2-3 sentences) and 5 distinct follow-up questions."
)

# ================
# Agents
# ================
planner_agent = Agent(
    name="PlannerAgent",
    instructions=PLANNER_PROMPT,
    model="gpt-4.1",
    output_type=WebSearchPlan,
)

search_agent = Agent(
    name="SearchAgent",
    instructions=SEARCH_PROMPT,
    tools=[WebSearchTool()],
    model_settings=ModelSettings(tool_choice="required"),
)

compressor_agent = Agent(
    name="CompressorAgent",
    instructions=COMPRESS_PROMPT,
    model="gpt-4.1",
    output_type=CompressedFindings,
)

writer_agent = Agent(
    name="WriterAgent",
    instructions=WRITER_PROMPT,
    model="o3-mini",
    output_type=ReportData,
)

# =====================
# UX helper (live progress)
# =====================
class Printer:
    def __init__(self, console: Console):
        self.live = Live(console=console)
        self.items: dict[str, tuple[str, bool]] = {}
        self.hide_done_ids: set[str] = set()
        self.live.start()

    def end(self) -> None:
        self.live.stop()

    def update_item(self, item_id: str, content: str, *, is_done: bool = False, hide_checkmark: bool = False) -> None:
        self.items[item_id] = (content, is_done)
        if hide_checkmark:
            self.hide_done_ids.add(item_id)
        self._flush()

    def mark_item_done(self, item_id: str) -> None:
        content, _ = self.items.get(item_id, (item_id, False))
        self.items[item_id] = (content, True)
        self._flush()

    def _flush(self) -> None:
        renderables: list[Any] = []
        for item_id, (content, is_done) in self.items.items():
            if is_done:
                prefix = "✅ " if item_id not in self.hide_done_ids else ""
                renderables.append(prefix + content)
            else:
                renderables.append(Spinner("dots", text=content))
        self.live.update(Group(*renderables))

# =====================
# Resilience helpers
# =====================
async def with_retry(coro_factory, *, retries: int = 2, base: float = 0.5, timeout_s: float = 45.0):
    for attempt in range(retries + 1):
        try:
            async with asyncio.timeout(timeout_s):
                return await coro_factory()
        except asyncio.CancelledError:
            raise
        except Exception:  # log-free here; callers can log context if needed
            if attempt == retries:
                raise
            await asyncio.sleep(base * (2 ** attempt) + random.random() * 0.2)

# =====================
# Orchestrator
# =====================
class ResearchManager:
    def __init__(self, *, max_concurrent: int = 6, timeout_s: float = 45.0, retries: int = 1):
        self.console = Console()
        self.printer = Printer(self.console)
        self.max_concurrent = max_concurrent
        self.timeout_s = timeout_s
        self.retries = retries

    async def run(self, topic: str, *, goals: Sequence[str] | None = None, constraints: Sequence[str] | None = None) -> ReportData:
        trace_id = gen_trace_id()
        with trace("DeepResearch", trace_id=trace_id):
            self.printer.update_item("trace", f"Trace: https://platform.openai.com/traces/trace?trace_id={trace_id}", is_done=True, hide_checkmark=True)
            brief = ResearchBrief(topic=topic, objectives=list(goals or []), constraints=list(constraints or []))

            self.printer.update_item("plan", "Planning searches...")
            plan: WebSearchPlan = await with_retry(lambda: Runner.run(planner_agent, f"Topic: {brief.topic}\nGoals: {brief.objectives}\nConstraints: {brief.constraints}"), timeout_s=self.timeout_s, retries=self.retries)
            plan = plan.final_output_as(WebSearchPlan)
            self.printer.update_item("plan", f"Plan ready · {len(plan.searches)} searches", is_done=True)

            findings = await self._perform_searches(plan)

            self.printer.update_item("compress", "Compressing findings...")
            compressed = await with_retry(lambda: Runner.run(compressor_agent, {"findings": [f.model_dump() for f in findings]}), timeout_s=self.timeout_s, retries=self.retries)
            compressed = compressed.final_output_as(CompressedFindings)
            self.printer.update_item("compress", "Compressed", is_done=True)

            self.printer.update_item("write", "Writing report…")
            stream = Runner.run_streamed(
                writer_agent,
                {
                    "brief": brief.model_dump(),
                    "compressed": compressed.model_dump(),
                },
            )

            # Stream progress for UX
            last = time.monotonic(); steps = [
                "Structuring…", "Drafting…", "Filling sections…", "Polishing…", "Finalizing…"
            ]
            idx = 0
            async for _ in stream.stream_events():
                now = time.monotonic()
                if now - last > 5 and idx < len(steps):
                    self.printer.update_item("write", steps[idx])
                    idx += 1
                    last = now

            self.printer.mark_item_done("write")
            report = stream.final_output_as(ReportData)
            self.printer.update_item("done", "Report ready", is_done=True)
            self.printer.end()
            return report

    async def _perform_searches(self, plan: WebSearchPlan) -> list[Finding]:
        with custom_span("web_search"):
            self.printer.update_item("search", "Searching web…")
            sem = asyncio.Semaphore(self.max_concurrent)
            total = len(plan.searches)
            completed = 0
            results: list[Finding] = []

            async def run_one(item: WebSearchItem) -> Optional[Finding]:
                async with sem:
                    prompt = f"Search term: {item.query}\nReason: {item.reason}"
                    res = await with_retry(lambda: Runner.run(search_agent, prompt), timeout_s=self.timeout_s, retries=self.retries)
                    out = str(res.final_output)
                    # Very light schema fitting — the search tool often returns markdown/link
                    return Finding(title=item.query, url=None, summary=out, evidence=[])

            tasks = [asyncio.create_task(run_one(s)) for s in plan.searches]
            for fut in asyncio.as_completed(tasks):
                try:
                    f = await fut
                    if f:
                        results.append(f)
                finally:
                    completed += 1
                    self.printer.update_item("search", f"Searching… {completed}/{total}")

            self.printer.mark_item_done("search")
            return results

# ================
# CLI
# ================
if __name__ == "__main__":
    topic = " ".join(sys.argv[1:]).strip() or "Impacts of low-orbit satellite constellations on weather forecasting accuracy"
    mgr = ResearchManager()
    report = asyncio.run(mgr.run(topic, goals=["Identify trade-offs", "Policy implications"]))
    print("\n===== SHORT SUMMARY =====\n")
    print(report.short_summary)
    print("\n===== REPORT =====\n")
    print(report.markdown_report)
    print("\n===== FOLLOW-UPS =====\n")
    for i, q in enumerate(report.follow_up_questions, 1):
        print(f"{i}. {q}")
