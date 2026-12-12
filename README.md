# Litfox — Multi-Agent English Literature Research & Study Companion

**Litfox** is a production-structured multi-agent AI system built with the **Google Agent Development Kit (ADK)** for English literature tutoring, close reading, concept explanation, and parallel multi-source research. It pairs a coordinator agent with five specialized sub-agents—backed by a read-only SQLite literature database, a stanza-aware ChromaDB vector library, live web search, and persistent per-student memory—served through both a custom ChatGPT-style SSE web interface and the ADK Dev UI.

## Key Capabilities

* **Natural Literary Tutoring (`Chat` mode):** Engages in conversational Q&A across all periods of English literature and world writing in English, adapting tone and academic depth to each student's level and goals.

* **Close Reading & Text Analysis (`Summarize text` mode):** Analyses user-pasted poems, passages, or chapters strictly from the supplied text—returning a structured breakdown of Summary, Key Points, Tone & Style, Literary Devices (with textual evidence), Themes, and poetic form/meter.

* **Concept Explanation (`Explain concept` mode):** Defines literary terms, movements, and critical concepts clearly, grounds them with a verified example from the database or library, and provides a concise essay tip.

* **Parallel Deep Research (`deep_dive_agent`):** Executes database, vector-library, and web-search researchers concurrently via `ParallelAgent`, then merges findings into a single cited, essay-level synthesis via `SequentialAgent`.

* **Grounded, Source-Tagged Responses:** Enforces strict anti-hallucination rules—every factual claim, date, or quotation is tagged by origin (`[database]`, `[library: <source>]`, or `[web]`).

## Multi-Agent Architecture

Litfox uses a **Coordinator + Specialist `AgentTool`** pattern. The root `litpal` coordinator agent manages conversation flow and student memory, delegating specialized tasks to five tools—including a nested parallel-to-sequential research pipeline.

![Litfox Multi-Agent Architecture](architecture/litfox-agent-flow.png)

```mermaid
flowchart TD
    U["User (Web UI / ADK Dev UI)"] --> C["litpal Coordinator (LlmAgent)"]
    C <--> M["Session Memory (save_user_preference / retrieve_user_preference)"]

    C --> DB["database_agent (SQLite Read-Only)"]
    C --> LIB["library_agent (ChromaDB Semantic RAG)"]
    C --> WEB["web_agent (Gemini Search / DuckDuckGo)"]
    C --> SUM["summarizer_agent (Close Reading)"]
    C --> DD["deep_dive_agent (SequentialAgent)"]

    subgraph DD_PIPE["Parallel Research -> Synthesis"]
        direction TB
        P["ParallelAgent"] --> DR["db_researcher"]
        P --> LR["library_researcher"]
        P --> WR["web_researcher (DuckDuckGo)"]
        DR --> SYN["synthesizer (LlmAgent)"]
        LR --> SYN
        WR --> SYN
    end

    DD --> DD_PIPE
```

### Agent & Tool Breakdown

| Component | ADK Pattern | Primary Tools / Backend | Responsibility |
| :--- | :--- | :--- | :--- |
| **`litpal`** | `LlmAgent` (Coordinator) | `save_user_preference`, `retrieve_user_preference`, 5 `AgentTool`s | Routes user intent, enforces citation/accuracy rules, adapts to student profile, and writes the final response. |
| **`database_agent`** | `LlmAgent` | `query_literature_db`, `search_database` (SQLite) | Executes read-only `SELECT` queries and cross-table keyword searches for authors, works, dates, periods, and literary terms. |
| **`library_agent`** | `LlmAgent` | `search_passages` (ChromaDB) | Performs cosine-similarity semantic search over chunked `.txt` poems, notes, and books to surface relevant passages by theme or imagery. |
| **`web_agent`** | `LlmAgent` | `google_search` (Gemini) or `web_search` (DuckDuckGo) | Retrieves current or external literary context (recent editions, prizes, adaptations, criticism) not present in local stores. |
| **`summarizer_agent`** | `LlmAgent` | Text-only analysis | Produces structured close-reading analyses strictly grounded in pasted passages without external plot injection. |
| **`deep_dive_agent`** | `SequentialAgent` + `ParallelAgent` | `db_researcher`, `library_researcher`, `web_researcher`, `synthesizer` | Queries all three knowledge sources concurrently and synthesizes a unified, cited answer that flags overlaps and disagreements. |

## Engineering Highlights

* **Hybrid Multi-Provider LLM Routing:** Uses LiteLLM to run the coordinator and core specialists on **Groq** (`groq/openai/gpt-oss-120b` by default, with optional `LITPAL_SPECIALIST_MODEL` override such as `gpt-oss-20b` for lower latency/cost), while selectively routing `web_agent` to **Gemini** (`gemini-2.5-flash-lite`) when `GOOGLE_API_KEY` is present for native Google Search grounding. The `deep_dive_agent` pipeline stays on Groq + DuckDuckGo to conserve Gemini API quota.

* **Read-Only SQL Safety & Dynamic Schema Discovery:** `litpal_agent/db.py` opens the SQLite knowledge base in strict read-only URI mode (`?mode=ro` + `PRAGMA query_only = ON`), blocks mutating statements via regex validation, enforces an 8-second `set_progress_handler` query timeout, truncates oversized cells, and automatically introspects tables/columns (`schema_text()`) into the database specialist's prompt.

* **Stanza-Aware Literary Chunking:** `litpal_agent/rag.py` chunks `.txt` works along blank-line stanza and paragraph boundaries (~900 characters with 120-character overlap, falling back to line-level splitting for long narrative poems) so poetic structure is preserved during ChromaDB retrieval.

* **Real-Time SSE Streaming & Persistent Sessions:** `server.py` wraps `google.adk.runners.Runner` and `DatabaseSessionService` (`sqlite+aiosqlite`) in a FastAPI endpoint (`/api/chat`) that streams partial tokens alongside live tool-status events (e.g., *"Asking the database specialist..."*, *"Researching in parallel (database, library, web)..."*).

* **Adaptive Student Memory:** Coordinator-scoped `ToolContext` state stores `user:level`, `user:course`, `user:favorite_authors`, `user:favorite_periods`, `user:studied_works`, and `user:goals` across turns.

## Screenshots

![Litfox 60-Second Demo](assets/litfox-demo.gif)

| Custom Web UI (`127.0.0.1:8000`) | Google ADK Dev UI (`127.0.0.1:8000/dev-ui`) |
| :---: | :---: |
|  |  |

> *Tip: Save your two screenshots into an `assets/` folder in the repository root with the filenames above so they render directly on GitHub.*

## Project Structure

```text
litfox/
├── server.py                  # FastAPI backend with SSE streaming & ADK session persistence
├── ingest.py                  # CLI entrypoint to chunk & index data/texts/*.txt into ChromaDB
├── check_db.py                # Verifies SQLite connection and prints auto-discovered schema
├── requirements.txt           # Python dependencies (google-adk, litellm, fastapi, ddgs, etc.)
├── .env.example               # Environment variable template
├── litpal_agent/
│   ├── __init__.py            # Exports root_agent for ADK discovery
│   ├── config.py              # Loads .env, resolves model names, DB path, and data dirs
│   ├── agent.py               # Coordinator, 5 specialists, Parallel/Sequential deep dive, memory
│   ├── db.py                  # Read-only SQLite connector, schema inspector, and safe SQL tools
│   ├── rag.py                 # Stanza-aware text chunker and ChromaDB semantic search
│   └── web.py                 # DuckDuckGo fallback web search tool
├── static/
│   └── index.html             # Single-page ChatGPT-style dark UI with mode selectors
├── data/
│   └── texts/
│       └── poems.txt          # Sample literary corpus for ChromaDB ingestion
└── chroma_db/                 # Persistent ChromaDB vector store
```

## Quick Start

### 1. Clone & Install Dependencies

```bash
git clone https://github.com/<your-username>/litfox.git
cd litfox
pip install -r requirements.txt

# Optional: enable local semantic search over data/texts/*.txt
pip install chromadb
```

### 2. Configure Environment Variables

Copy `.env.example` to `.env` and fill in your credentials and database path:

```bash
cp .env.example .env
```

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | Yes | — | Groq API key used by LiteLLM for the coordinator and specialists. |
| `GOOGLE_API_KEY` | Optional | — | Enables native Google Search grounding on `web_agent`; falls back to DuckDuckGo if omitted. |
| `LITPAL_DB_PATH` | Optional\* | Auto-detected in `data/*.db` | Full path to your read-only SQLite literature database. |
| `LITPAL_MODEL` | Optional | `groq/openai/gpt-oss-120b` | Primary model for the coordinator, summarizer, and synthesizer. |
| `LITPAL_SPECIALIST_MODEL` | Optional | Matches `LITPAL_MODEL` | Lighter/faster model override for specialist agents (e.g., `groq/openai/gpt-oss-20b`). |
| `LITPAL_SEARCH_MODEL` | Optional | `gemini-2.5-flash-lite` | Gemini model used by `web_agent` when `GOOGLE_API_KEY` is set. |

*\*Alternatively, drop any `.db` or `.sqlite` file directly into `data/` and `config.py` will detect it automatically.*

### 3. Verify Database & Ingest Texts

```bash
# Confirm SQLite connection and inspect the schema exposed to the agent
python check_db.py

# Build/update the ChromaDB vector index from data/texts/*.txt
python ingest.py
```

### 4. Run the Application

**Option A — Custom Web UI (FastAPI + SSE):**

```bash
uvicorn server:app --reload
```

Open `http://127.0.0.1:8000` in your browser.

**Option B — Google ADK Dev UI (for agent graph & trace inspection):**

```bash
adk web
```

Select `litpal_agent` from the agent dropdown at `http://127.0.0.1:8000/dev-ui`.

## Extending the Knowledge Base

* **SQLite Database:** Point `LITPAL_DB_PATH` to any English literature SQLite database. Clear table and column names improve generated `SELECT` accuracy—run `python check_db.py` to review what the agent sees.

* **Text Library (RAG):** Place additional `.txt` files (poems, essays, study notes) inside `data/texts/` (one work per file; the filename becomes the source citation) and re-run `python ingest.py`.

> **Note on Repository Scope:** This public repository is a curated showcase containing architecture diagrams, a 60-second demo walkthrough, sanitized guardrail snippets, and mock evaluation benchmarks for portfolio and CV review. To protect proprietary implementation details, the complete production codebase is maintained in a private repository—happy to walk through the full system live during technical interviews.

## Developer Information

* **Developer & Project Coordinator:** Minhajul Khan
* **Project Type:** University Research Project
* **Organization:** Binary Sust
