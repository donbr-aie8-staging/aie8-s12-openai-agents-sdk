# 🧭 Teaching Guide: Building Research Workflows with the OpenAI Agents SDK

## 🎯 Learning Objectives
- Understand the **core architecture** of the OpenAI Agents SDK.
- Build and orchestrate **multi-agent pipelines** with typed I/O.
- Implement asynchronous **research and summarization workflows**.
- Interpret **traces, structured outputs, and real-time progress**.
- Extend the workflow for domain-specific tasks (e.g., PRDs, evaluations).

---

## 🧠 Conceptual Overview
This guide demonstrates a structured, reproducible multi-agent system using the **OpenAI Agents SDK**. It mirrors the logic of ODR/LangGraph with a simplified SDK-native pattern.

```mermaid
flowchart TD
    A[User Query] --> B[PlannerAgent\nGenerates WebSearchPlan]
    B --> C[SearchAgent\nExecutes Web Searches]
    C --> D[WriterAgent\nSynthesizes Markdown Report]
    D --> E[Console Printer + Trace Visualization]
```

---

## 🧩 Agent Architecture

| Agent | Role | Model | Output Type |
|--------|------|--------|-------------|
| **PlannerAgent** | Decomposes user queries into search intents | `gpt-4.1` | `WebSearchPlan` |
| **SearchAgent** | Performs and summarizes each web query | `gpt-4.1` + `WebSearchTool` | `str` |
| **WriterAgent** | Synthesizes findings into a structured report | `o3-mini` | `ReportData` |

```mermaid
sequenceDiagram
    participant U as User
    participant RM as ResearchManager
    participant P as PlannerAgent
    participant S as SearchAgent
    participant W as WriterAgent

    U->>RM: Provide research topic
    RM->>P: Plan searches (topic)
    P-->>RM: WebSearchPlan (list of queries)
    loop for each query (async)
        RM->>S: Search(query, reason)
        S-->>RM: Summary snippet
    end
    RM->>W: Compose report (query + summaries)
    W-->>RM: ReportData (summary, markdown, follow-ups)
    RM-->>U: Show progress + final report
```

---

## 📦 Data Models (Typed I/O)

```mermaid
classDiagram
    class WebSearchItem {
        +str reason
        +str query
    }
    class WebSearchPlan {
        +List~WebSearchItem~ searches
    }
    class ReportData {
        +str short_summary
        +str markdown_report
        +List~str~ follow_up_questions
    }

    WebSearchPlan "1" *-- "many" WebSearchItem : contains
```

✅ **Teaching Tip:** Have students view these schemas in the trace viewer to see how structured outputs aid debugging and reuse.

---

## ⚙️ Orchestration Logic
`ResearchManager` coordinates the full pipeline with tracing and live progress.

```mermaid
stateDiagram-v2
    [*] --> Plan
    Plan: Plan Searches
    Plan --> Search: WebSearchPlan
    Search: Async Web Searches
    Search --> Write: Summaries
    Write: Streamed Report Writing
    Write --> Done: ReportData
    Done --> [*]
```

**Observability**
- `trace()` + `custom_span()` integrate with **OpenAI Traces**.
- Live console progress via **Rich** spinners and checkmarks.

---

## 🚀 Hands-On Exercises
1. **PRD Writer**: Add `PRDWriterAgent` that outputs PRDs (Goals, User Stories, Acceptance Criteria, Constraints).
2. **Timeout/Retry**: Wrap `Runner.run(...)` with `asyncio.timeout()` and exponential backoff.
3. **Concurrency Tuning**: Vary `max_concurrent` and observe throughput vs. stability.
4. **Schema Evolution**: Add `sources: list[str]` to `ReportData`, then fix prompts to comply.

---

## 📊 Extension Ideas
- Add **CriticAgent** to review and gate the final report.
- Emit metrics to **Logfire**/**Phoenix**; compare runs across model settings.
- Export outputs and traces as datasets for **evaluation**.

---

## 🧠 Discussion Questions
- Why do **typed outputs** outperform plain prompt chaining for reliability?
- How does **observability** (Traces + Rich UI) simplify debugging?
- Map SDK concepts to **LangGraph** (nodes/edges/state): where do they align or differ?

---

## 📚 Suggested Reading
- OpenAI Agents SDK Docs
- Pydantic BaseModel
- Python `asyncio` patterns
- Rich Console Library

