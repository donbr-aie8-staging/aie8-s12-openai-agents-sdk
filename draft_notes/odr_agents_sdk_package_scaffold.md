# OpenAI Agents SDK — ODR-Style Package Scaffold

Below is a minimal, production-leaning package layout that mirrors **Open Deep Research** phases using the **OpenAI Agents SDK**. Copy these files into a repo (or I can export a zip on request).

---

## 📁 Project Structure

```
openai-agents-odr/
├── pyproject.toml
├── README.md
├── src/
│   └── odr_agents_sdk/
│       ├── __init__.py
│       ├── models.py
│       ├── prompts.py
│       ├── agent_factory.py
│       ├── orchestrator.py
│       └── tools/
│           ├── __init__.py
│           └── web_search.py
├── scripts/
│   └── odr_cli.py
└── tests/
    └── test_smoke.py
```

---

## 🔧 `pyproject.toml`
```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "openai-agents-odr"
version = "0.1.0"
description = "OpenAI Agents SDK research pipeline (ODR-style)"
authors = [{name = "Your Name"}]
readme = "README.md"
requires-python = ">=3.10"
dependencies = [
  "pydantic>=2.7",
  "rich>=13.7",
  "openai-agents>=0.0.7",
]

[tool.black]
line-length = 100

[tool.isort]
profile = "black"

[tool.pytest.ini_options]
addopts = "-q"
pythonpath = ["src"]
```

---

## 📘 `README.md`
```markdown
# OpenAI Agents SDK — ODR-Style Pipeline

This package implements a research workflow (Plan → Search → Compress → Write) using the OpenAI Agents SDK.

## Quickstart
```bash
pip install -e .
export OPENAI_API_KEY=...  # set once per shell
python scripts/odr_cli.py "Impacts of low-orbit satellites on weather forecasting"
```

## Layout
- `odr_agents_sdk.models` — Pydantic schemas for typed I/O
- `odr_agents_sdk.prompts` — role prompts for each agent
- `odr_agents_sdk.agent_factory` — creates configured agents
- `odr_agents_sdk.tools.web_search` — wraps the search tool
- `odr_agents_sdk.orchestrator` — async pipeline with retries, timeouts, concurrency, streaming

## Extend
- Swap models in `agent_factory` (e.g., `o3-mini` vs `gpt-4.1`)
- Add a `CriticAgent` hop before finalizing
- Emit metrics to Logfire/Phoenix
```
```

---

## 🧱 `src/odr_agents_sdk/__init__.py`
```python
from .models import (
    ResearchBrief,
    WebSearchItem,
    WebSearchPlan,
    Finding,
    CompressedFindings,
    ReportData,
)
from .agent_factory import make_agents
from .orchestrator import ResearchManager

__all__ = [
    "ResearchBrief",
    "WebSearchItem",
    "WebSearchPlan",
    "Finding",
    "CompressedFindings",
    "ReportData",
    "make_agents",
    "ResearchManager",
]
```

---

## 🧩 `src/odr_agents_sdk/models.py`
```python
from __future__ import annotations
from typing import Optional, List
from pydantic import BaseModel, Field

class ResearchBrief(BaseModel):
    topic: str
    objectives: List[str] = Field(default_factory=list)
    constraints: List[str] = Field(default_factory=list)

class WebSearchItem(BaseModel):
    query: str
    reason: str

class WebSearchPlan(BaseModel):
    searches: List[WebSearchItem]

class Finding(BaseModel):
    title: str
    url: Optional[str] = None
    summary: str
    evidence: List[str] = Field(default_factory=list)

class CompressedFindings(BaseModel):
    clusters: List[List[Finding]]
    key_points: List[str]

class ReportData(BaseModel):
    short_summary: str
    markdown_report: str
    follow_up_questions: List[str]
```

---

## 🗣️ `src/odr_agents_sdk/prompts.py`
```python
PLANNER_PROMPT = (
    "You are a research planner. Given a topic and goals, produce 8-16 targeted web searches. "
    "Each search MUST include a short reason. Prefer high-signal primary sources."
)

SEARCH_PROMPT = (
    "You are a web research agent. For the given search term, browse using the provided tool, "
    "then return a concise finding: title, link (if any), and a 3-6 sentence summary with key evidence."
)

COMPRESS_PROMPT = (
    "You are a research compressor. Group similar findings, deduplicate, and extract non-overlapping key points."
)

WRITER_PROMPT = (
    "You are a senior analyst. Compose a well-structured Markdown report from compressed findings. "
    "Include an executive short summary (2-3 sentences) and exactly 5 distinct follow-up questions."
)
```

---

## 🏭 `src/odr_agents_sdk/agent_factory.py`
```python
from __future__ import annotations
from typing import Tuple

from .models import WebSearchPlan, CompressedFindings, ReportData
from .prompts import PLANNER_PROMPT, SEARCH_PROMPT, COMPRESS_PROMPT, WRITER_PROMPT

# Reuse your existing SDK integration wrappers
from agents import Agent, WebSearchTool, Runner
from agents.model_settings import ModelSettings


def make_agents() -> Tuple[Agent, Agent, Agent, Agent]:
    """Create configured agents: planner, searcher, compressor, writer."""
    planner = Agent(
        name="PlannerAgent",
        instructions=PLANNER_PROMPT,
        model="gpt-4.1",
        output_type=WebSearchPlan,
    )

    searcher = Agent(
        name="SearchAgent",
        instructions=SEARCH_PROMPT,
        tools=[WebSearchTool()],
        model_settings=ModelSettings(tool_choice="required"),
    )

    compressor = Agent(
        name="CompressorAgent",
        instructions=COMPRESS_PROMPT,
        model="gpt-4.1",
        output_type=CompressedFindings,
    )

    writer = Agent(
        name="WriterAgent",
        instructions=WRITER_PROMPT,
        model="o3-mini",
        output_type=ReportData,
    )

    return planner, searcher, compressor, writer
```

---

## 🛠️ `src/odr_agents_sdk/tools/web_search.py`
```python
"""Tool wrapper placeholder.

If your project already exposes `WebSearchTool` via `agents`, you may not need this.
This file exists to make it easy to swap in a different search backend later.
"""
from __future__ import annotations

# from agents import WebSearchTool  # reuse your existing one

class WebSearch:  # example shim if you need one later
    def __init__(self):
        ...
```

---

## 🚦 `src/odr_agents_sdk/orchestrator.py`
```python
from __future__ import annotations
import asyncio
import time
import random
from typing import Optional, Sequence, List

from rich.console import Console, Group
from rich.live import Live
from rich.spinner import Spinner

from .models import (
    ResearchBrief,
    WebSearchItem,
    WebSearchPlan,
    Finding,
    CompressedFindings,
    ReportData,
)
from .agent_factory import make_agents

# trace utilities from your existing integration
from agents import Runner, custom_span, gen_trace_id, trace


class _Printer:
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
        renderables = []
        for item_id, (content, is_done) in self.items.items():
            if is_done:
                prefix = "✅ " if item_id not in self.hide_done_ids else ""
                renderables.append(prefix + content)
            else:
                renderables.append(Spinner("dots", text=content))
        self.live.update(Group(*renderables))


async def _with_retry(coro_factory, *, retries: int = 2, base: float = 0.5, timeout_s: float = 45.0):
    for attempt in range(retries + 1):
        try:
            async with asyncio.timeout(timeout_s):
                return await coro_factory()
        except asyncio.CancelledError:
            raise
        except Exception:
            if attempt == retries:
                raise
            await asyncio.sleep(base * (2 ** attempt) + random.random() * 0.2)


class ResearchManager:
    def __init__(self, *, max_concurrent: int = 6, timeout_s: float = 45.0, retries: int = 1):
        self.console = Console()
        self.printer = _Printer(self.console)
        self.max_concurrent = max_concurrent
        self.timeout_s = timeout_s
        self.retries = retries
        self.planner, self.searcher, self.compressor, self.writer = make_agents()

    async def run(self, topic: str, *, goals: Sequence[str] | None = None, constraints: Sequence[str] | None = None) -> ReportData:
        trace_id = gen_trace_id()
        with trace("ODR", trace_id=trace_id):
            self.printer.update_item("trace", f"Trace: https://platform.openai.com/traces/trace?trace_id={trace_id}", is_done=True, hide_checkmark=True)
            brief = ResearchBrief(topic=topic, objectives=list(goals or []), constraints=list(constraints or []))

            self.printer.update_item("plan", "Planning searches…")
            plan_res = await _with_retry(lambda: Runner.run(self.planner, f"Topic: {brief.topic}\nGoals: {brief.objectives}\nConstraints: {brief.constraints}"), timeout_s=self.timeout_s, retries=self.retries)
            plan = plan_res.final_output_as(WebSearchPlan)
            self.printer.update_item("plan", f"Plan ready · {len(plan.searches)} searches", is_done=True)

            findings = await self._perform_searches(plan)

            self.printer.update_item("compress", "Compressing findings…")
            comp_res = await _with_retry(lambda: Runner.run(self.compressor, {"findings": [f.model_dump() for f in findings]}), timeout_s=self.timeout_s, retries=self.retries)
            compressed = comp_res.final_output_as(CompressedFindings)
            self.printer.update_item("compress", "Compressed", is_done=True)

            self.printer.update_item("write", "Writing report…")
            stream = Runner.run_streamed(self.writer, {"brief": brief.model_dump(), "compressed": compressed.model_dump()})

            last = time.monotonic(); steps = ["Structuring…", "Drafting…", "Filling sections…", "Polishing…", "Finalizing…"]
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

    async def _perform_searches(self, plan: WebSearchPlan) -> List[Finding]:
        with custom_span("web_search"):
            self.printer.update_item("search", "Searching web…")
            sem = asyncio.Semaphore(self.max_concurrent)
            total = len(plan.searches)
            completed = 0
            results: List[Finding] = []

            async def run_one(item: WebSearchItem) -> Optional[Finding]:
                async with sem:
                    prompt = f"Search term: {item.query}\nReason: {item.reason}"
                    res = await _with_retry(lambda: Runner.run(self.searcher, prompt), timeout_s=self.timeout_s, retries=self.retries)
                    out = str(res.final_output)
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
```

---

## 🖥️ `scripts/odr_cli.py`
```python
#!/usr/bin/env python
from __future__ import annotations
import asyncio
import sys
from odr_agents_sdk import ResearchManager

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
```

---

## ✅ `tests/test_smoke.py`
```python
from odr_agents_sdk import ResearchManager
import pytest
import asyncio

@pytest.mark.asyncio
async def test_manager_instantiates():
    mgr = ResearchManager()
    assert mgr.max_concurrent > 0
```

---

### Notes
- This scaffold expects your existing `agents` integration (Agent, Runner, WebSearchTool, trace utilities). If you prefer, I can switch it to direct OpenAI SDK calls.
- To add a **PRD writer** variant, duplicate `WRITER_PROMPT` as `PRD_WRITER_PROMPT` and register another writer in `agent_factory`; then gate in `orchestrator` with a flag.
- For **evaluation parity**, I can wire in Logfire/Phoenix hooks or LangSmith traces.

