# Architecture

How Atlas fits together. Keep this short and current as the design evolves.

## The big picture

```
┌─────────────────────────────────────────────────────────────┐
│  Browser (frontend/)  — plain HTML/CSS/JS                    │
│  chat UI · agent builder · tool toggles · approvals · email  │
└───────────────┬─────────────────────────────────────────────┘
                │  HTTP + Server-Sent Events  (/api/*)
┌───────────────▼─────────────────────────────────────────────┐
│  FastAPI  (backend/api/)                                     │
│  one router per feature; thin — just translates HTTP <-> core │
└───────────────┬─────────────────────────────────────────────┘
                │  plain function calls (no web types)
┌───────────────▼─────────────────────────────────────────────┐
│  Core domain  (backend/core/)                                │
│                                                              │
│   THE HARNESS (agents/runner)                                │
│     context ──> assemble prompt: instructions, core          │
│     │           memories, skills index, summary, recent turns│
│     ▼                                                        │
│     llm provider ──> Ollama | Claude | OpenAI-compatible     │
│     │   (tool calls?)                                        │
│     ▼                                                        │
│     permissions (allow / ask / deny) ──> tools               │
│     │                     built-ins · docs search · MCP      │
│     └── results back into context; compact when it's full   │
│                                                              │
│   memory · rag (embed / store / retrieve) · skills (SKILL.md)│
│                                                              │
│   model_hub ──> sources: Ollama library · Hugging Face ·     │
│                 local .gguf · (other registries)             │
│   storage_usage ──> bytes per category (chats, models, …)    │
└───────────────┬─────────────────────────────────────────────┘
                │
   services/ (email, research, hardware)  ·  data/ (JSON, markdown, SQLite)
   models on disk: Ollama's models folder · Hugging Face cache
```

## Layers & the one rule

1. **frontend/** — what the user sees. Talks only to `/api/*`.
2. **api/** — FastAPI routers. Thin: validate input, call core, stream output.
3. **core/** — the actual logic. **Must not import FastAPI.** This keeps it
   testable and reusable from a script or CLI.
4. **services/** — features that compose core (email, research, hardware).
5. **data/** — local persistence (gitignored, per-machine). Model weights are
   the exception: they live where their tool keeps them (Ollama's models folder,
   the Hugging Face cache), and Atlas manages them through `core/model_hub/`.

The one rule that keeps this clean: **dependencies point downward.** `api`
depends on `core`; `core` never depends on `api`.

## Key abstractions

- **`ChatProvider`** (`core/llm/base.py`) — the seam between Atlas and any model.
  Local vs API is just a different provider; nothing else changes. It streams
  plain text at first, then typed events (text / thinking / tool call / done).
- **`DecisionProvider`** (`core/llm/`, Phase 8) — a second, smaller seam for
  *decision models* (TypeSafe's Jev format): a state + typed questions in
  (yes/no, pick-one, score), answers with probabilities out. Local Ollama or
  hosted Jev. Used for triage, the "enough sources?" check, and tool guards.
- **Agent** = model + instructions (`AGENTS.md`) + allowed tools with permissions
  + memory + context policy, stored as data in `data/agents/<name>/`.
- **Tool** = a function + a JSON schema + a permission. A registry maps name →
  tool so the harness can dispatch a model's tool call.
- **MCP** = external tool servers exposed through the *same* tool interface, so
  built-ins and MCP tools are interchangeable to the agent.
- **Context** (`core/context/`) = the token budget, the order the prompt is
  assembled in, the stuff/search/retrieve router, and compaction.
- **Memory / Skills / Characters** = data the assistant reads, writes, and (for
  skills) improves over time. Skills follow the Agent Skills `SKILL.md` format.
- **`ModelSource`** (`core/model_hub/`, Phase 3) — the seam for *managing* models,
  separate from `ChatProvider` (which *talks* to them). Each source implements
  `search` / `download` (yields progress) / `delete` / `list_installed`:
  - **Ollama library** → Ollama `/api/pull` and `/api/delete`.
  - **Hugging Face, GGUF** → the same Ollama pull with an `hf.co/<user>/<repo>:<quant>`
    name; `huggingface_hub` is only used to search repos and list quant files.
  - **Hugging Face, raw files** (Whisper, Piper, rerankers) → `huggingface_hub`
    into the HF cache; deleted via `scan_cache_dir()`.
  - **Local file** → upload a `.gguf` with `/api/blobs`, name it with `/api/create`.
  - Later: other registries (ModelScope, direct URLs) are just another class.
  Routes (`api/routes/models.py`) and the UI see one merged list with a source
  tag, so adding a source never touches them.
- **Storage usage** (`core/storage_usage/`, Phase 3) — a registry of
  *category → folder or size function* (conversations, models per source,
  agents, characters, skills, memory DB, RAG index) behind `GET /api/storage`.
  Each feature registers its own data with one line. Sizes are **computed on
  read, never stored** in the data itself (a file can't know its size before
  it's written, and the number goes stale on every save). Per-item sizes
  (`size_bytes` on a conversation, model or character) come from the same
  helpers. Disk usage and live RAM/VRAM (`/api/ps`) are reported separately.

## Request lifecycle (chat)

1. Browser POSTs `{messages, model}` to `/api/chat`.
2. The chat router calls the provider's `stream_chat(...)`.
3. The provider streams chunks from Ollama's `/api/chat`.
4. The router re-emits them as SSE; the browser appends them live.

When agents land (Phases 4–5), step 2 becomes "run the harness":
assemble context → call model → if it asks for tools, check permissions (maybe
pause for the user's approval), run them, add the results → repeat until it
answers in words → compact if the window is getting full. The transport stays
identical; the SSE frames just carry typed events (thinking, tool call, tool
result, text) instead of bare text.

## Why these choices

- **Ollama** — dead-simple local model serving with a clean REST API (and an
  OpenAI-compatible one at `/v1`).
- **FastAPI** — async (good for streaming), typed, tiny learning curve.
- **uv** — one tool for Python versions, the venv, and locked dependencies.
- **No frontend framework** — you wanted to design with HTML/CSS directly, and
  it removes a build step while learning. Swap in React/Svelte later if desired.
- **Data-as-files** — agents/characters/skills are inspectable and shareable.

## Context strategies (stuff → search → retrieve)

The model only knows what's in its context window, so every feature that uses
your data has to decide how to get it there. Atlas picks the **cheapest strategy
that fits** (`core/context/`):

1. **Stuff** — small enough? Put it straight in the prompt. Nothing can be
   "missed", and there's no pipeline to maintain.
2. **Search** — tens-to-hundreds of files? Give the agent `docs` tools (list,
   grep, read) and let it look things up, like a coding agent does.
3. **Retrieve (RAG)** — a large or growing corpus? Embed chunks once and fetch
   the top-k by meaning (`core/rag/`), later with hybrid keyword + vector search.

You build all three by hand (Phase 6) and measure them on your own docs. Phase
13 scales retrieval up *inside SQLite* (sqlite-vec + FTS5 hybrid search) behind
the same `core/rag/` interface. A vector database (Chroma/Qdrant) and frameworks
— **LlamaIndex** / **LangChain** for retrieval, **LangGraph** for multi-step
orchestration (Phase 14) — are an optional, informed comparison later, never a
starting dependency.
