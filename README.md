# FlowReel

Turn a pull request into an MP4 that animates how data moves between your services.

FlowReel reads a PR (or any git diff, or just a repo), statically extracts the service-flow graph — who calls whom, which HTTP endpoints, queues, and databases are touched — and renders a [Manim](https://www.manim.community/) animation of packets traveling along those paths. Nodes and edges the PR changed pulse in yellow.

> **Honest limitation:** static analysis cannot fully recover runtime dataflow across service boundaries. The output is an *illustrative approximation of the architecture*, not a verified execution trace.

## How it works

```
ingest → parse → graph → layout → scene → render
```

1. **ingest** — acquire the code + diff: a GitHub PR (via `gh`), a local git ref, or a plain repo.
2. **parse** — per-file extraction of imports, call sites, and served routes. Python via stdlib `ast`; JavaScript/TypeScript via tree-sitter.
3. **graph** — assemble a `ServiceGraph`: nodes are services/modules, edges are flows (`call | http | publish | consume | db`), each edge backed by `file:line` evidence. Diff hunks mark what changed.
4. **layout** — layered left-to-right layout, normalized into Manim's frame.
5. **scene** — build a `SceneSpec`: the nodes, edges, and an ordered list of animation beats (packet travels, highlights, change pulses). Node budget enforced — beyond ~10 nodes a video is noise.
6. **render** — a fixed Manim component library turns the `SceneSpec` into the MP4. Deterministic: same spec, same video.

**The one design rule:** the LLM never writes Manim code. The optional LLM stage (`--llm`) only emits schema-validated JSON — it resolves cross-service HTTP edges (matching call URLs to served routes) and writes human-readable labels. Every stage boundary is a typed pydantic model; invalid data fails loudly instead of flowing downstream.

## Install

Requirements: [uv](https://docs.astral.sh/uv/), `ffmpeg` on PATH. (`gh` CLI only for PR mode. No LaTeX needed.)

```bash
uv sync
```

## Usage

```bash
# whole repo -> MP4
uv run flowreel run --repo path/to/repo -o out/flow.mp4

# local diff mode: pulse what changed since a ref
uv run flowreel run --repo path/to/repo --diff HEAD~1 -o out/flow.mp4

# GitHub PR mode (needs `gh auth login`)
uv run flowreel run --pr owner/repo#123 -o out/flow.mp4

# stop after analysis and inspect the graph IR
uv run flowreel graph --repo path/to/repo --out graph.json

# render a hand-written SceneSpec directly (skip analysis)
uv run flowreel render examples/demo_scene.json -o out/demo.mp4
```

Quality: `-q l|m|h|k` (480p15 → 4K). Iterate at `l`, ship at `h`.

### LLM refinement (optional)

Off by default — the pipeline is fully deterministic without it. Enable with `--llm` to redirect external HTTP edges to the internal services that serve them and to humanize labels. Works with **any OpenAI-compatible provider or local model**:

```bash
# local Ollama
export LLM_BASE_URL=http://localhost:11434/v1 LLM_MODEL=llama3.1 LLM_API_KEY=ollama

# or any hosted provider
export LLM_BASE_URL=... LLM_MODEL=... LLM_API_KEY=...

uv run flowreel run --repo path/to/repo --llm -o out/flow.mp4
```

Responses are validated against a pydantic schema at temperature 0; invalid responses are retried with the error fed back, then hard-fail. Proposals referencing nonexistent nodes/edges are dropped — a confused model can degrade polish, never structure.

## Languages

- **Python** — imports, call sites, Flask/FastAPI route decorators
- **JavaScript / TypeScript** — ES imports and `require()`, call sites, Express-style routes

Call classification (http/db/queue) is keyword-heuristic: `requests`/`httpx`/`fetch`/`axios` → http, `execute`/`query`/`insert_one` → db, `publish`/`basic_publish` → queue, and so on. Exotic clients may be missed; the sets in `flowreel/parse/python.py` are the tuning knob.

## Development

```bash
uv run pytest        # test suite
```

Repo layout mirrors the pipeline: `flowreel/{ingest,parse,graph,layout,scene,render,llm}` with all cross-stage models in `flowreel/ir.py`. `render/` never imports `llm/` — see `CLAUDE.md` for the full design constraints and build order.

Status: M0–M4 done (render engine, Python analysis, LLM refinement, diff highlighting, JS/TS support). Remaining: M5 polish (payload transforms, title cards, branding) and packaging as an Agent Skill.
