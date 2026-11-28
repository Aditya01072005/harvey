# Harvey — Local AI Architecture

## 1. System Overview

Harvey is a local-first, multi-product AI sales intelligence application extending the original Harvey/Sellbird platform.

The restricted application separates public website research, local AI inference, persistent storage and user interaction.

## 2. Architecture Diagram

```mermaid
flowchart TD
    User[User] --> UI[Local Web Dashboard]
    UI --> API[Authenticated FastAPI]
    API --> Store[Local Storage Layer]
    Store --> DB[(SQLite)]
    API --> Queue[Persistent Job Queue]
    Queue --> Worker[Sequential AI Worker]
    Worker --> Engine[Local Intelligence Engine]
    Engine --> Brain[Brain Interface]
    Brain --> Ollama[Ollama Runtime]
    Ollama --> Qwen[Qwen3 4B]
    Engine --> RAG[Local Evidence Retrieval]
    RAG --> MiniLM[MiniLM Embedding Model]
    RAG --> DB
    API --> Collector[Public Website Collector]
    Collector --> Website[Public Websites]
    Collector --> RAG
    Engine --> Store
```

## 3. Core Modules

| Module | Responsibility |
|---|---|
| `sellbird/ollama_runtime.py` | Local Ollama communication and inference logging |
| `sellbird/brain.py` | AI inference abstraction |
| `sellbird/hardware.py` | Hardware detection and model recommendations |
| `sellbird/local_store.py` | Business, product and prospect persistence |
| `sellbird/local_intelligence.py` | Eight AI sales workflows |
| `sellbird/local_embeddings.py` | Local embedding generation |
| `sellbird/local_evidence.py` | Evidence indexing and semantic retrieval |
| `sellbird/local_research.py` | Public website collection |
| `sellbird/local_jobs.py` | Persistent job queue |
| `sellbird/local_worker.py` | Sequential background job execution |
| `sellbird/local_api.py` | Local sales intelligence API |
| `sellbird/local_dashboard.py` | Restricted local application entry point |
| `sellbird/web/local.html` | Dashboard structure |
| `sellbird/web/local.css` | Dashboard styling |
| `sellbird/web/local.js` | Frontend interaction and API integration |

## 4. Database Design

The application uses SQLite with product-scoped records.

| Table | Purpose |
|---|---|
| `local_businesses` | Business information and generated profiles |
| `local_products` | Product descriptions, pricing and benefits |
| `local_product_icps` | Product-specific ideal customer profiles |
| `local_product_prospects` | Prospect information and generated intelligence |
| `local_evidence_chunks` | Cached text and local embeddings |
| `local_ai_jobs` | Persistent AI execution state |

### Entity Relationships

```mermaid
erDiagram
    BUSINESS ||--o{ PRODUCT : owns
    PRODUCT ||--o| ICP : defines
    PRODUCT ||--o{ PROSPECT : contains
    PROSPECT ||--o{ EVIDENCE_CHUNK : has
    BUSINESS ||--o{ AI_JOB : schedules
    PRODUCT o|--o{ AI_JOB : scopes
    PROSPECT o|--o{ AI_JOB : scopes
```

Product-specific scoping prevents prospect intelligence and ICP information from being unintentionally mixed across products.

## 5. Local AI Inference

The inference pipeline uses Qwen3:4b through Ollama.

- Endpoint: `http://127.0.0.1:11434`
- Execution device: CPU on the tested machine
- Context window configuration: 4096 tokens
- Structured JSON output
- Local model availability checks
- Inference duration and token-count logging
- No automatic cloud fallback

Ollama cloud functionality is disabled using `OLLAMA_NO_CLOUD=1`.

## 6. AI Sales Workflows

The intelligence engine supports:

1. Business profile generation.
2. Product-specific ICP generation.
3. Prospect research.
4. Buying-signal classification.
5. Business problem statement generation.
6. Personalized outreach generation.
7. Prospect scoring.
8. Reply classification.

Generated results are validated and persisted in SQLite.

## 7. Local Retrieval-Augmented Generation

The evidence pipeline uses `sentence-transformers/all-MiniLM-L6-v2`.

Processing stages:

1. Collect permitted public website information or import existing text.
2. Divide the text into overlapping chunks.
3. Generate 384-dimensional embeddings locally.
4. Store text and embeddings in SQLite.
5. Embed the user's query or AI research context.
6. Retrieve relevant evidence using cosine similarity.
7. Supply relevant evidence to the local language model.

Once the models and evidence are downloaded, retrieval and AI inference can operate without external services.

## 8. Job Queue and Failure Handling

AI tasks are persisted before execution.

```mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Running
    Running --> Completed
    Running --> Failed
    Failed --> Queued: Manual retry
    Completed --> [*]
```

The worker executes jobs sequentially to reduce CPU and memory pressure.

If Ollama is unavailable:

- The affected AI job is marked failed.
- An error message is recorded.
- Existing stored data remains accessible.
- The dashboard remains operational.
- No cloud inference fallback is activated.
- Failed jobs can be retried after Ollama restarts.

Duplicate active jobs for the same task and record are rejected.

## 9. Security Boundaries

The restricted dashboard binds to `127.0.0.1:5555`.

Security controls include:

- Local dashboard authentication.
- Host and origin validation.
- Product-scoped database access.
- Parameterized SQL queries.
- Public website URL validation.
- robots.txt checks.
- Restricted local inference endpoint.
- No automatic email sending.

The original upstream integrations remain in the repository but are not exposed through the restricted local dashboard.

## 10. Online and Offline Boundaries

| Operation | Internet required |
|---|---|
| Initial dependency installation | Yes |
| Initial model downloads | Yes |
| New public website collection | Yes |
| Cached evidence retrieval | No |
| Local embedding inference | No |
| Local LLM inference | No |
| SQLite operations | No |
| Local dashboard | No |
| Job queue and retry | No |

## 11. Design Trade-offs

- Qwen3:4b was selected to balance model capability and available system memory.
- CPU inference avoids requiring a dedicated GPU.
- Sequential execution reduces resource contention but limits throughput.
- SQLite simplifies local deployment without a separate database server.
- The existing HTML, CSS and JavaScript frontend approach avoids introducing a separate frontend build system.
- Outreach remains draft-only to support human review.
- AI-generated claims and qualification scores require human verification.

The architecture prioritizes local execution, reproducibility, low operating cost and compatibility with consumer hardware.