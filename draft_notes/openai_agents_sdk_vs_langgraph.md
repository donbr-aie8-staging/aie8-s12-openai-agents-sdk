Great starting point. The file already demonstrates a clean **3-agent pipeline** (planner → searcher → writer), typed I/O with Pydantic, async fan-out for search, and basic tracing/progress UI. 

Below is (1) a tight review with high-impact improvements and (2) a teaching plan that maps your SDK concepts to what students already know from **LangGraph/open_deep_research** (prompts, state, utils, orchestration).

# Code review → quick wins

* **Don’t shadow built-ins**
  Rename local `input` variables in `_search` and `_write_report` to `prompt`. (Prevents confusion with `input()` earlier.)

* **Async resilience**
  Add **timeouts** and **retries with jitter** around `Runner.run(...)` and tool calls; propagate `asyncio.CancelledError`. Use `asyncio.timeout()` and a small retry helper.

* **Concurrency control**
  You’re batching with `max_concurrent=5`; wrap calls with an `asyncio.Semaphore` (or `TaskGroup` on 3.11+) to enforce limits even if batches overlap during refactors.

* **Progress cadence**
  In the writer stream loop, use `time.monotonic()` and a fixed interval to debounce UI updates (clock-safe, smoother UX).

* **Validation & observability**
  Guard `result.final_output_as(WebSearchPlan)` and `ReportData` with try/except to surface schema errors to the UI (e.g., “planner returned 0 searches”), and include the **trace_id** field in logs.

* **Config knobs**
  Make `max_concurrent`, `request_timeout_s`, and `max_retries` constructor args in `ResearchManager` so students can tune behavior live.

* **Types**
  Prefer `Sequence[str]` for `search_results` in `_write_report` (you don’t mutate); return `Optional[str]` explicitly from `_search`.

* **Consistency**
  Standardize agent naming (e.g., `"SearchAgent"` vs `"Search agent"`)—names show up in traces.

* **Security ergonomics**
  Keep `getpass` for API key; consider `.env` + `dotenv` in class so students don’t retype.

> If you want, I can drop in a 12-line retry/timeout mixin and a tiny `Semaphore` helper you can paste in without changing your public API.

# How to teach it (map to LangGraph mental models)

Students already “get” LangGraph, so lean into **isomorphism**:

| SDK concept (your file)                 | LangGraph mental model            | What to say in class                                                |
| --------------------------------------- | --------------------------------- | ------------------------------------------------------------------- |
| `Agent(...)` (planner/searcher/writer)  | **Nodes** with roles/instructions | “Each Agent is a typed node with a contract (Pydantic output).”     |
| `Runner.run(...)` / `run_streamed(...)` | **Edges / Executes node**         | “Runner executes the node, logs a span under the run trace.”        |
| `WebSearchPlan`, `ReportData`           | **Typed state / message schema**  | “We pass structured state, not raw strings → easier eval & reuse.”  |
| `ResearchManager.run()`                 | **Orchestrator/Controller**       | “Graph controller calling nodes in order; fan-out for search.”      |
| `trace`, `custom_span`, `trace_id`      | **Observability**                 | “OpenAI Traces as your run viewer; every step is inspectable.”      |
| `Printer` (rich live UI)                | **Progress Bus**                  | “Non-blocking progress; pairs well with streams.”                   |

# 60-minute class plan (hands-on)

**0–10 min | Why SDK vs “prompt chains”**

* Reproducibility (typed outputs), observability (traces), composability (agents/tools).
* Show the top-level flow: **Planner → Search (parallel) → Writer**. 

**10–20 min | Agents + Schemas**

* Read `WebSearchItem / WebSearchPlan / ReportData` and how `output_type=` gates model output.
* Change one field live (e.g., add `sources: list[str]` to `ReportData`) and watch the writer fail → fix the prompt to satisfy schema. 

**20–35 min | Orchestration & Concurrency**

* Walk `ResearchManager._perform_searches`: discuss `as_completed`, batches, backpressure, adding `Semaphore`.
* Insert a 30-second artificial delay in one search to illustrate concurrency and progress updates. 

**35–45 min | Streaming & UX**

* Show `run_streamed` and the writing status messages; switch to `monotonic()` and a 5s cadence.
* Point out that stream completion must be awaited before reading `final_output_as(...)`. 

**45–60 min | Extensions lab (choose one)**

1. **PRD Writer**: swap `WRITER_PROMPT` to output a **Cursor Project Rules PRD** sectioned as: Goals, Non-Goals, User Stories, Acceptance Criteria, Constraints.
2. **Critic Agent**: add a post-writer `CriticAgent` that returns (`verdict: Literal["pass","revise"]`, `notes: str`); if “revise”, call writer again with notes.
3. **Evaluator**: add a tiny heuristic (length, section coverage) and log to trace for each run.

# Minimal code nits you can live-edit while teaching

* Rename `input` locals:

```python
prompt = f"Search term: {item.query}\nReason for searching: {item.reason}"
result = await Runner.run(search_agent, prompt)
```

* Add timeout + retry wrapper (conceptual):

```python
async def _with_retry(coro_factory, retries=2, base=0.5):
    for k in range(retries + 1):
        try:
            async with asyncio.timeout(30):
                return await coro_factory()
        except asyncio.CancelledError:
            raise
        except Exception as e:
            if k == retries:
                return None
            await asyncio.sleep(base * (2 ** k))
```

Use as:

```python
return await _with_retry(lambda: Runner.run(search_agent, prompt))
```

* Guard schema casts:

```python
try:
    plan = result.final_output_as(WebSearchPlan)
except Exception as e:
    self.printer.update_item("planning", f"Planner error: {e}", is_done=True)
    raise
```

* Debounce with monotonic:

```python
last = time.monotonic()
async for _ in stream.stream_events():
    now = time.monotonic()
    if now - last > 5 and idx < len(messages):
        self.printer.update_item("writing", messages[idx]); idx += 1; last = now
```

# Tie-in to the LangGraph repo you referenced

When students look at **open_deep_research** they’ll see:

* **Role-specific prompts** and utilities (your `PLANNER/SEARCH/WRITER_PROMPT` parallel that pattern).
* **Typed artifacts** passed between steps (your Pydantic models).
* **Central orchestrator** that sequences work and manages parallel sub-tasks (your `ResearchManager`).

Your lesson can literally be “**LangGraph mental model, SDK implementation**”: same mental map, different framework ergonomics.

---

If you want, I can generate a **lesson notebook** (Markdown + code cells) from this file—Phase headers, live-coding checkpoints, and 3 short exercises—so you can run it in Cursor/Jupyter with minimal prep.
