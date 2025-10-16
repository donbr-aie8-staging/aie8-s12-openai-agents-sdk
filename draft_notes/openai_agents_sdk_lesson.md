# Lesson Notebook: Building a Research Assistant with the OpenAI Agents SDK

---

## 🎯 Objective
Teach students how to design, orchestrate, and observe multi-agent systems using the **OpenAI Agents SDK**, by dissecting and extending the provided `openai-agents-sdk.py` file.

Students will learn to:
- Define Agents with clear roles and typed outputs.
- Compose multi-agent orchestration with observability and concurrency.
- Extend a working SDK pipeline to generate PRDs (Product Requirement Documents).

---

## 🧩 1. Conceptual Overview

### The Big Picture

| Concept | Description |
|----------|--------------|
| **Agent** | A structured LLM with defined `instructions`, optional `tools`, and a `BaseModel` output schema. |
| **Runner** | Executes agents deterministically and records their outputs in OpenAI Traces. |
| **Trace / custom_span** | Built-in observability context for step-level inspection and debugging. |
| **Pydantic Models** | Typed I/O contracts that ensure reproducible, structured agent communication. |
| **ResearchManager** | The orchestrator that chains planner → searcher → writer with concurrency and progress updates. |

💡 **Analogy to LangGraph:** Each `Agent` here is like a **LangGraph node**, while `Runner.run()` acts as the **edge** that executes transitions. The `ResearchManager` is the **controller** managing flow and state.

---

## 🧱 2. Agents & Data Models

### Agents
Each agent corresponds to a well-defined research stage:

```python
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

writer_agent = Agent(
    name="WriterAgent",
    instructions=WRITER_PROMPT,
    model="o3-mini",
    output_type=ReportData,
)
```

Explain:
- `model` determines capability (reasoning depth vs latency).
- `output_type` enforces JSON schema compliance.
- `tools` provide controlled function execution.

### Pydantic Models
```python
class WebSearchItem(BaseModel):
    reason: str
    query: str

class WebSearchPlan(BaseModel):
    searches: list[WebSearchItem]

class ReportData(BaseModel):
    short_summary: str
    markdown_report: str
    follow_up_questions: list[str]
```

Emphasize that **structured outputs are key for multi-agent scaling and evaluation.**

---

## ⚙️ 3. Orchestration Flow

### The `ResearchManager`
```python
async def run(self, query: str) -> None:
    trace_id = gen_trace_id()
    with trace("Research trace", trace_id=trace_id):
        self.printer.update_item("starting", "Starting research...", is_done=True)
        plan = await self._plan_searches(query)
        results = await self._perform_searches(plan)
        report = await self._write_report(query, results)
```

This is your pipeline:

```
PlannerAgent → WebSearchPlan
      ↓
SearchAgent (async fan-out)
      ↓
WriterAgent → ReportData
```

### Concurrency Example
Show this snippet:
```python
for i in range(0, len(plan.searches), 5):
    batch = plan.searches[i:i+5]
    tasks = [asyncio.create_task(self._search(item)) for item in batch]
    for task in asyncio.as_completed(tasks):
        result = await task
```
Explain how `as_completed()` allows incremental updates and how a `Semaphore` could bound concurrency.

---

## 🔍 4. Observability & Live Feedback

### Tracing
The `trace()` context integrates with OpenAI Traces:
```python
with trace("Research trace", trace_id=trace_id):
    ...
```
Students can open trace URLs like:
```
https://platform.openai.com/traces/trace?trace_id={trace_id}
```

### Live Console UI
Explain the `Printer` class — `rich` components drive dynamic feedback.
Show how spinners change to checkmarks and emphasize non-blocking design.

---

## 🧪 5. Hands-on Exercises

### Exercise 1 — Add a PRD Writer Agent
Add a new agent:
```python
prd_writer_agent = Agent(
    name="PRDWriterAgent",
    instructions="Write a Product Requirement Document (PRD) with sections: Goals, Non-Goals, User Stories, Acceptance Criteria, and Constraints.",
    model="o1-mini",
    output_type=ReportData,
)
```
Integrate it as an optional final stage in `ResearchManager.run()`.

### Exercise 2 — Add Timeouts and Retries
Add a helper:
```python
async def with_retry(coro_factory, retries=2):
    for k in range(retries + 1):
        try:
            async with asyncio.timeout(30):
                return await coro_factory()
        except Exception as e:
            if k == retries:
                raise
            await asyncio.sleep(0.5 * (2 ** k))
```
Use it in `_search` and `_plan_searches`.

### Exercise 3 — Schema Evolution
Add a field `sources: list[str]` to `ReportData`, re-run, and fix downstream prompt compliance.

---

## 🧠 6. Reflection & Discussion

Ask students:
- “What guarantees does typed I/O give you that plain prompt chaining does not?”
- “How does tracing make this system more teachable and debuggable than black-box agent calls?”
- “What parallels can you draw between this SDK pipeline and LangGraph nodes/edges/state?”

---

## 🧾 7. Lesson Flow Summary

| Time | Topic | Format |
|------|--------|--------|
| 0–10 | The Why: SDK vs. prompt chaining | Discussion + diagram |
| 10–25 | Agents, Models, Prompts | Code walkthrough |
| 25–40 | Orchestration & Tracing | Live demo |
| 40–55 | Exercises (PRD agent, retry, schema) | Pair coding |
| 55–60 | Reflection & Wrap-up | Discussion |

---

## 🧩 8. Extension Ideas

- Integrate **Logfire** or **Phoenix** for metrics and cost traces.
- Add a **CriticAgent** that reviews the report before finalization.
- Use `Dataset.from_dict()` to create golden evaluation sets.
- Run comparative traces for different model settings.

---

**End of Lesson**

