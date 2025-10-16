# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a learning project for Session 12 of the AI Engineering (AIE) course, focused on building multi-agent research systems using the OpenAI Agents SDK. The primary implementation is a deep research agent that performs web searches and generates comprehensive reports.

## Dependencies & Environment

**Package Manager:** This project uses `uv` for dependency management (uv.lock present).

**Python Version:** Requires Python >=3.13

**Key Dependencies:**
- `openai-agents>=0.0.7` - Core framework for building agents
- `jupyter>=1.1.1` - Notebook environment
- `logfire>=3.12.0` - Logging and tracing
- `nest_asyncio` - Enables nested async execution in Jupyter

**Setup:**
```bash
# Install dependencies with uv
uv sync

# Activate virtual environment
source .venv/bin/activate

# Run the Python script
python openai-agents-sdk.py

# Or use Jupyter
jupyter notebook openai-agents-sdk.ipynb
```

## Architecture

### Multi-Agent System Design

The codebase implements a three-agent research system with the following architecture:

**1. PlannerAgent (openai-agents-sdk.py:128-133)**
- Model: `gpt-4.1`
- Purpose: Takes a user query and generates 5-20 web search terms
- Output: Structured `WebSearchPlan` with search items containing reasoning and queries
- Prompt: `PLANNER_PROMPT` at line 9

**2. SearchAgent (openai-agents-sdk.py:135-140)**
- Purpose: Executes web searches and produces concise summaries (2-3 paragraphs, <300 words)
- Tools: `WebSearchTool()` (built-in OpenAI SDK tool)
- ModelSettings: `tool_choice="required"` - forces tool use
- Prompt: `SEARCH_PROMPT` at line 14

**3. WriterAgent (openai-agents-sdk.py:142-147)**
- Model: `o3-mini` (reasoning model)
- Purpose: Synthesizes search results into comprehensive markdown reports (1000+ words, 5-10 pages)
- Output: Structured `ReportData` with summary, markdown report, and 5 follow-up questions
- Prompt: `WRITER_PROMPT` at line 23

### Core Components

**ResearchManager (openai-agents-sdk.py:153-278)**
- Orchestrates the entire research workflow
- Manages async execution with batched concurrent searches (max 5 concurrent)
- Provides rich terminal UI with progress indicators via `Printer` utility
- Key methods:
  - `_plan_searches()`: Invokes PlannerAgent
  - `_perform_searches()`: Batches and executes searches in parallel
  - `_search()`: Individual search execution with error handling
  - `_write_report()`: Streams report generation with progress updates

**Printer Utility (openai-agents-sdk.py:64-97)**
- Custom Rich-based UI for live progress tracking
- Manages multiple concurrent status items (planning, searching, writing)
- Provides spinner animations and checkmarks for task completion

### Data Models (Pydantic)

All structured outputs use Pydantic BaseModel for type safety:

- `WebSearchItem`: Individual search with reason and query
- `WebSearchPlan`: List of web searches
- `ReportData`: Final output with summary, report, and follow-up questions

## Running the Code

**Interactive Execution:**
The main script prompts for:
1. OpenAI API key (via getpass)
2. Research query (user input)

Then executes the full research pipeline asynchronously.

**Entry Point:**
```python
asyncio.run(main())  # Line 288
```

**Key Execution Note:**
- Uses `nest_asyncio.apply()` to enable async in Jupyter notebooks
- All agent execution uses `Runner.run()` or `Runner.run_streamed()`
- Tracing enabled via `trace()` context manager with trace_id for OpenAI platform

## OpenAI Agents SDK Patterns

### Agent Creation Pattern
```python
agent = Agent(
    name="AgentName",
    instructions="System prompt",
    model="gpt-4.1",  # or "o3-mini"
    tools=[WebSearchTool()],  # Optional
    output_type=PydanticModel,  # Structured output
    model_settings=ModelSettings(tool_choice="required")  # Optional
)
```

### Runner Execution Patterns

**Synchronous (awaited):**
```python
result = await Runner.run(agent, "input message")
output = result.final_output_as(PydanticModel)
```

**Streaming:**
```python
result = Runner.run_streamed(agent, "input")
async for event in result.stream_events():
    # Handle streaming events
final = result.final_output_as(PydanticModel)
```

### Tracing & Observability

All runs wrapped in trace context for OpenAI platform monitoring:
```python
trace_id = gen_trace_id()
with trace("Research trace", trace_id=trace_id):
    # Agent execution
    # View at: https://platform.openai.com/traces/trace?trace_id={trace_id}
```

### Custom Spans
Use `custom_span()` to group related operations:
```python
with custom_span("Search the web"):
    # Multiple search operations
```

## Important Implementation Details

**Concurrency Control:**
- Searches are batched (max 5 concurrent) to avoid overwhelming APIs
- Uses `asyncio.create_task()` and `asyncio.as_completed()` for parallel execution

**Error Handling:**
- Individual search failures are caught and logged, but don't stop the pipeline
- Returns `None` on search failure, filtered from results

**Streaming UX:**
- Writer agent uses streaming with timed UI updates (every 5 seconds)
- Predefined progress messages create illusion of detailed progress

**Deduplication:**
- Follow-up questions are deduplicated using a set before display

## Testing & Development

No formal test suite present. Development workflow:

1. Modify agent prompts (PLANNER_PROMPT, SEARCH_PROMPT, WRITER_PROMPT)
2. Adjust structured output models (WebSearchPlan, ReportData)
3. Run script or notebook to test end-to-end
4. Check traces on OpenAI platform for debugging

## Output Structure

Final output includes:
1. **Report Summary** - 2-3 sentence overview
2. **Full Markdown Report** - 1000+ word detailed analysis
3. **Follow-up Questions** - 5 unique questions for further research

Sample outputs available in `sample_output/` directory.

## Project Context

This is a learning assignment (Session 12) focused on:
- Building multi-agent systems with OpenAI Agents SDK
- Implementing Planner-Searcher-Writer agent patterns
- Using structured outputs (Pydantic models)
- Managing async workflows with proper concurrency
- Implementing rich terminal UX for agent progress

The assignment also has an advanced option to create a PRD (Product Requirement Document) generator for use with Cursor AI.
