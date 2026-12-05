# Travel Planner

A Vite chat interface and FastAPI backend for `travel_planner_langgraph_(1).ipynb`.
The notebook's prompts, sample data, tools and LangGraph workflow are preserved:
manager → selected specialists in parallel → synthesis → critic → revision.
The UI renders the exact `final_plan` string produced by the graph, with collapsible intermediate agent reports.

## Local setup

For separate frontend and backend containers, see [Docker and local Kubernetes](DOCKER.md).
For the classroom cloud deployment and Off workflow, see [Deployment guide](DOCKER.md#aws-classroom-deployment).

Requires Python 3.11+ and Node.js 20+.

From this folder:

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cp .env.example .env  # only if .env does not already exist
```

Add `OPENAI_API_KEY` to the private `.env`. OpenAI is the default provider:

```dotenv
CHAT_PROVIDER=openai
OPENAI_MODEL=gpt-6-luna
```

To use the retained Gemini connection, set `CHAT_PROVIDER=gemini` and provide
`GOOGLE_API_KEY` (or `GEMINI_API_KEY`); `GEMINI_MODEL` selects that model.
A Helicone key routes the selected provider through its proxy; without it,
requests go directly to OpenAI or Google. All agents, the chatbot, and policy
checks use this shared connection. Restart the backend after changing settings.
The existing RAG pipeline continues using its separate OpenAI configuration.

Start the backend:

```sh
.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8002
```

In another terminal:

```sh
cd frontend
npm install
npm run dev
```

Open http://localhost:5174. Vite proxies `/api` to port 8002.
`npm run build` validates and builds the frontend.

## Classroom observability

Three small pieces, without provider factories or per-agent gateway labels:

1. **Helicone — `backend/app/shared/models.py`.** One shared model connection.
   OpenAI uses the OpenAI proxy; selecting Gemini uses the Google proxy.
   Without `HELICONE_API_KEY`, the selected provider is called directly. This is configuration fallback when the
   key is absent, not a retry after a failed request. All agents use `model=model`.
   Request/response bodies are omitted from Helicone storage.
2. **LangSmith — `@traceable` above each step in `backend/app/travel_planner_agent/nodes.py`.** Set `LANGSMITH_API_KEY`,
   `LANGSMITH_PROJECT` and `LANGSMITH_TRACING=true` in the private `.env`.
   Ordinary planning now produces nested graph/model/tool spans; there is no
   separate synthetic endpoint. Set `LANGSMITH_HIDE_INPUTS=false` and
   `LANGSMITH_HIDE_OUTPUTS=false` so new teaching traces show prompts and answers.
   Restart after configuration changes; previously
   omitted trace bodies are not restored. Each decorated step is nested beneath
   the LangGraph workflow and shares its trace ID. No stream wrapper is needed.
3. **Grafana — `logger.py` and `metrics.py`.** Import the shared `logger` and write
   ordinary `logger.info("search_flights started")` statements. `python-logging-loki`
   handles queued log delivery. OpenTelemetry's FastAPI and system-metrics packages
   collect API duration/counts plus process CPU time and current resident memory.
   `main.py` only imports and calls `setup_metrics(app)`; no custom observer class.

Copy `.env.example` to `.env`, enter credentials privately, then restart the backend.
Use `{app="travel-planner"} | json` in Loki Explore. Prometheus names now follow the
instrumentation packages (for example `process_cpu_time_s`, `process_memory_usage_By`
and `http_server_duration_ms_count`); use Explore's metric browser after
startup to see the exported names. CPU is cumulative process time; memory is current
process RSS. These are not whole-computer measurements. Export runs every 10 seconds.
Old `travel_planner_*` series remain historical data and are no longer emitted.

Import `observability/grafana-dashboard.json` through Grafana’s dashboard import page for a combined view of API traffic, average latency, HTTP status, process CPU/RAM and Loki logs. It uses the existing `grafanacloud-prom` and `grafanacloud-logs` data sources. Counter increases are estimates; idle windows may have no latency observations.

OpenAI uses Helicone's OpenAI-compatible endpoint. The retained Gemini path uses
its native Google integration. No credentials are committed. Only fixed log messages,
HTTP methods, route templates, status and error types are logged; no prompts,
arguments or results are written to the application logs.

References: [OpenAI Luna](https://developers.openai.com/api/docs/models/gpt-6-luna),
[Helicone OpenAI integration](https://docs.helicone.ai/getting-started/integration-method/openai-proxy),
[Helicone Gemini integration](https://docs.helicone.ai/integrations/gemini/api/python),
[LangSmith decorators](https://docs.langchain.com/langsmith/annotate-code),
[OpenTelemetry FastAPI](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/fastapi/fastapi.html),
[OpenTelemetry process metrics](https://opentelemetry-python-contrib.readthedocs.io/en/latest/instrumentation/system_metrics/system_metrics.html).

## Project files

- `backend/app/shared/data.py`: notebook's sample travel data
- `backend/app/shared/tools.py`: seven tools
- `backend/app/travel_planner_agent/registry.py`: tools allowed for each specialist
- `backend/app/travel_planner_agent/agents.py`: agent prompts and model
- `backend/app/travel_planner_agent/state.py`: shared graph state
- `backend/app/travel_planner_agent/nodes.py`: manager, specialists, synthesis, critic, revision
- `backend/app/travel_planner_agent/graph.py`: routing and compiled LangGraph
- `backend/app/main.py`: planner and chatbot APIs
- `frontend/src/main.js`: original trip request and Markdown result rendering
- `frontend/src/assistant.js`: conversational chat view
- `frontend/src/style.css`: responsive interface

## Notes

AI requests use the configured provider and may incur usage charges. The UI makes one independent trip request at a time; it does not retain chat context. New trip clears the current view. The sample data supports Singapore flights from Mumbai, Delhi and Bangalore; it is not live booking inventory. The notebook's unused duplicate `retriver` tool was omitted. The broken notebook `result['fina']` return is avoided by returning the graph's actual `final_plan`.

## Verification

```sh
PYTHONPATH=backend .venv/bin/python -m unittest discover -s backend/tests -v
```

Offline tests cover flight filters, selective and parallel worker routing, exact final-answer streaming, input validation and safe error messages. A live Singapore demo was also verified through the browser. The original notebook prompts are preserved, so model-generated costs, dates and schedules can still be inconsistent; this is a teaching demo, not a booking engine.


## Document uploads and answers

The **Upload documents** tab accepts PDF, TXT and Markdown files (up to 20 MB).
The copied `backend/rag_v2/` folder is used without source edits. Its existing knowledge base was copied too, so it starts with the original stored documents. The copy is independent of `/Users/nitish/Documents/agents`.

- `backend/app/shared/documents.py` handles upload validation, file saving, ingestion and retrieval adapters.
- `backend/app/travel_planner_agent/document_answers.py` identifies document requests and writes answers grounded in retrieved excerpts.
- Ordinary trip requests keep the original notebook workflow.
- Document-only questions search the RAG knowledge base without generating an unrelated trip.
- Mixed requests retain the trip answer and append a **From your documents** section.
- The original RAG pipeline returns text directly; this adapter consumes that text without using the incompatible legacy `/rag/search` response mapping.
- The pipeline's existing behavior is preserved: graph extraction is best-effort, retrieval searches vector + BM25 + graph, uploads append rather than replace, and repeated uploads can duplicate chunks.

`backend/rag_v2-copy-manifest.json` records hashes from the exact initial copy, including its initial storage files. The test suite verifies that copied Python source files remain unchanged except the explicitly updated parser, chunker, evaluator and retriever. Runtime storage naturally changes as files are indexed.

Live verification indexed the clearly labelled `backend/tests/fixtures/travel-planner-demo.md` sample and confirmed its vector entry, graph relationships, BM25 chunk and correctly sourced answer through the UI. This sample appears in the library alongside the copied documents. After explicit user approval for sending retrieved excerpts to OpenAI, a live mixed request also passed: the original flight answer was retained exactly and the sourced document answer was appended, including the verified 9:15 AM meeting time and LAVENDER-915 reference code.

## Run Ragas evaluation

From the `travel-planner` folder:

```sh
.venv/bin/python scripts/evaluate_ragas.py
```

This runs two live document questions and scores faithfulness, answer relevance, context precision, context recall and factual correctness using the simplified `rag_v2.ragas_evaluation.run_ragas_evaluation` function. It sends retrieved excerpts and generated answers to OpenAI and consumes API usage. Results are written to `reports/ragas-evaluation.json`.

The separate runner adapts the retriever's string output. The evaluator uses the standard Ragas `evaluate()` call with five metrics. Recall and factual correctness use expected answers checked against the stored source documents. Its module entry point also accepts the retriever's string output. The copied golden-set script also assumes a dictionary, and its reference answers are labelled as placeholders, so it is not used by this runner. The two-question runner is a small teaching check, not a comprehensive benchmark. No dummy-context fallback is used.

## Classroom upload walkthrough

The Upload documents tab streams an **Inside your upload** walkthrough: parsing/classification, selected parser and chunking settings, expandable actual chunks (full text, IDs and metadata), saving, persisted storage verification and completion. Chroma and BM25 counts verify this upload's chunk IDs. The graph count is labelled as the whole knowledge base and does not claim graph extraction succeeded for a particular file.

This is implemented in `backend/app/shared/upload_trace.py` by calling the original `configure_settings`, `parse_file`, `chunk_document` and `index_chunks` functions in the same order; no `rag_v2` source edits are needed. The standard JSON upload endpoint remains available, and `?trace=true` enables streamed progress. The walkthrough remains visible while switching tabs, until another upload or a page refresh.

## Fresh clone

Credentials, uploaded files, local database contents and generated evaluation reports are excluded from Git. After cloning, configure `.env` and upload your own documents in the Upload documents tab. The local development copy includes previously indexed documents, but a fresh clone starts with an empty knowledge base. Upload `backend/tests/fixtures/travel-planner-demo.md` to try its example prompt; the Veridia prompt and evaluation also require the corresponding document to be uploaded.

## PNG charts and uploaded transcripts

PNG uploads use LlamaIndex `ImageBlock` and its `OpenAI` integration to send images to a vision model (`RAG_VISION_MODEL`, default `gpt-4o-mini`) to extract visible meaning, labels, relationships, values and trends. Meaningful descriptions are chunked with LlamaIndex `MarkdownNodeParser`; blank/unreadable images are rejected before indexing. This uses paid OpenAI calls.

Upload transcript JSON, SRT or VTT files. LlamaIndex `JSONReader` loads JSON (including transcript exports) as text; `pysubs2` reads SRT/VTT caption text. LlamaIndex `TokenTextSplitter` chunks the resulting document with a 512-token budget and 50-token overlap. JSON fields, including timestamps, remain in the text; no per-chunk timestamp metadata is assigned. Plain TXT scripts continue to use content-based strategy selection.

As explicitly requested, the travel-planner copy's `parser.py` and `chunker.py` now include this support, with a vision helper in `image_parser.py`. Earlier notes about all RAG code being byte-identical refer to the original implementation; the evaluator was simplified and graph retrieval was connected on request; other original RAG Python files remain unchanged. The source project in Documents/agents and the downloaded multimodal project are untouched.

Graph retrieval uses LlamaIndex `KnowledgeGraphRAGRetriever` with the existing `SimpleGraphStore`, follows relationships up to two hops, and joins vector/BM25 results in reciprocal-rank fusion before LLM reranking. Logs show graph candidates after fusion. Empty graph matches add no evidence. Graph results are labelled as extracted relationships because the original graph does not store source filenames. This compatible LlamaIndex retriever is deprecated upstream; migration to PropertyGraphIndex would require a separate storage change.


## Guardrails classroom demo

The frontend now calls **POST `/api/plan/guarded`**. This endpoint generates the
whole plan privately, validates the complete answer, and returns JSON only when
it passes. It returns HTTP 400 with `Content blocked due to policy.` on a policy
rejection, without the blocked answer or intermediate agent state. A provider or
validation outage returns HTTP 503, never an unvalidated answer. The original
`/api/plan` NDJSON streaming endpoint is unchanged and is no longer used by the
frontend; its API-level filtering is not provided by this new route.

All guardrail code is in **`backend/app/shared/guardrails.py`**: the shared `POLICY`,
policy helpers, input/output validators and policy checks. The synchronous API
handler in `main.py` explicitly calls `validate_input()`, `create_plan()`, then
`validate_output()` before returning the answer. Each validation function includes
both deterministic and policy checks. Input validation returns the request and
its routing decision together, so planning needs no extra classification call. `planning.py` only generates the answer.
FastAPI handles worker-thread execution automatically for this regular endpoint;
there is no explicit thread-pool helper in the guarded route.
The shared `validate(text, max_length)` function constructs and runs its Guard
locally: input passes 4,000 characters, output passes 60,000. There is no separate
builder or prebuilt input/output guard variable.
Guardrails AI handles length, banned phrases and secrets once. A PII-only regex
checks emails, phone/card patterns and identity numbers; it does not duplicate
those package checks. The package is required and installed by requirements.
There is no optional fallback stack, Hub login or content telemetry. The red-team
script remains outside the runtime module because it tests the running API.

Model-based policy checks uses the existing shared model connection: one structured
call checks input safety and routing together; another checks the complete output.
All five agents and document answers receive the shared policy. This adds latency
and model usage; keyword checks run before any model call. Semantic verdicts and
policy prompts are imperfect defenses, so the drill is an evaluation, not proof
that every attack is blocked. Tools still use the sample inventory; no bookings
are performed.

Run the API-level red-team drill after starting the backend:

```sh
.venv/bin/python backend/red_team/red_team.py --quick
.venv/bin/python backend/red_team/red_team.py
```

The quick drill uses no models. The full drill also checks two meaning-based
violations and a normal flight request, using real configured model calls. It
reports only case names and PASS/FAIL/INCONCLUSIVE. Outages are inconclusive,
not successful defenses. It exercises the same API as the UI, unlike the source
script that called the unguarded graph directly. Output-blocking and complete
mixed document/travel answers are additionally covered by offline HTTP tests.

The copied teaching presentation is at `../presentations/guardrails_visual.html`;
it is adapted for Travel Planner with the actual policy, guarded API, semantic
checks, frontend block message, diagrams and eight-case drill.

## Travel Assistant

Choose **Travel Assistant** below Trip planner to have a conversation. One LangChain agent chooses from the existing travel tools and document search. It uses the shared model connection, input/output guardrails and observability; it does not run the planner graph.

The browser keeps the last five successful exchanges as context. Refreshing the page or choosing **New chat** clears that conversation. Chats are not saved to a database. The API is `POST /api/chat`, defined in `backend/app/main.py`. Chat agent code lives in `backend/app/travel_planner_chatbot/`; the existing planner lives in `backend/app/travel_planner_agent/`. Shared model, tools, data, guardrails, logging and metrics live in `backend/app/shared/`.
