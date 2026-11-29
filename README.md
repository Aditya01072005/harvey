# Harvey — Local AI Sales Agent

A fully local, multi-product AI sales intelligence application built by extending the open-source Harvey/Sellbird platform.

- **Developed by:** Aditya Chauhan
- **Project:** EDXSO AI Engineer Internship Assignment
- **License:** AGPL-3.0-only

## Demo Video

[Watch the complete project demonstration](https://drive.google.com/file/d/17rqfA8h_a2aOb1N4xzzn-Bsv09t-bEwS/view?usp=sharing)

## Overview

Harvey helps businesses understand their target customers, research prospects, identify buying signals, prioritize opportunities and generate personalized outreach drafts using locally hosted AI models.

The application uses Ollama for language model inference, Sentence Transformers for local semantic retrieval and SQLite for persistent storage.

No paid AI API, cloud inference subscription or paid prospecting service is required for the local application.

## Key Features

- Local Ollama inference with Qwen3:4b.
- Hardware detection and model recommendations.
- Multiple businesses and products.
- Product-specific Ideal Customer Profiles (ICPs).
- Public website research and local evidence import.
- Offline semantic search and retrieval-augmented generation.
- Buying-signal identification.
- AI-generated business problem statements.
- Prospect scoring from 0 to 100.
- Personalized email draft generation.
- Reply classification.
- Persistent AI job queue with manual retry.
- Authenticated local web dashboard.
- Graceful handling of Ollama service failures.

## Technology Stack

| Component | Technology |
|---|---|
| Programming language | Python 3.11+ |
| Backend | FastAPI |
| Frontend | HTML, CSS, JavaScript |
| Database | SQLite, aiosqlite |
| Local inference | Ollama |
| Language model | Qwen3:4b |
| Embedding model | all-MiniLM-L6-v2 |
| Embedding framework | Sentence Transformers |
| Semantic similarity | NumPy |
| Website research | BeautifulSoup, HTTPX |
| Hardware detection | psutil |
| Testing | pytest, pytest-asyncio |

## Architecture

```mermaid
flowchart TD
    UI[Local Web Dashboard] --> API[Authenticated FastAPI]
    API --> DB[(SQLite)]
    API --> Queue[Persistent AI Job Queue]
    Queue --> Worker[Sequential AI Worker]
    Worker --> Intelligence[Sales Intelligence Engine]
    Intelligence --> Ollama[Local Ollama - Qwen3]
    Intelligence --> RAG[Local Evidence Retrieval]
    RAG --> Embeddings[Sentence Transformers]
    RAG --> DB
    API --> Research[Public Website Research]
    Research --> RAG
    Intelligence --> DB
```

Public website research requires internet access. Once evidence and models are available locally, AI inference and semantic retrieval do not require external services.

## Hardware Requirements

Recommended configuration:

- 64-bit operating system.
- Python 3.11 or newer.
- 16 GB RAM for the standard model.
- Approximately 10 GB of available storage as a starting estimate; additional space may be required for dependencies and models.
- Dedicated GPU is optional.

### Tested Hardware

| Component | Configuration |
|---|---|
| Operating system | Windows 11 |
| Processor | Intel Core i5-1135G7 |
| Physical CPU cores | 4 |
| Logical CPU cores | 8 |
| RAM | 16 GB |
| Graphics | Intel Iris Xe |
| Inference device | CPU |
| Standard model | Qwen3:4b |
| High-performance recommendation | Qwen3:8b |

The high-performance model is a hardware-based recommendation and was not benchmarked on the development machine.

## Installation

### 1. Clone the repository

```powershell
git clone -b local-ai-sales-agent https://github.com/Aditya01072005/harvey.git
cd harvey
```

### 2. Create a Python virtual environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
python -m pip install --upgrade pip
python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
python -m pip install -e ".[dev]"
```

### 4. Install Ollama

Download Ollama from https://ollama.com/download.

Download the standard model:

```powershell
ollama pull qwen3:4b
```

### 5. Download the local embedding model

Run the following command from the repository root:

```powershell
python -c "from sentence_transformers import SentenceTransformer; model = SentenceTransformer('sentence-transformers/all-MiniLM-L6-v2', device='cpu', trust_remote_code=False); model.save('models/all-MiniLM-L6-v2')"
```

Model and dependency downloads require an initial internet connection.

### 6. Start Ollama in local-only mode

Quit any existing Ollama desktop application or server before running:

```powershell
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

Verify that the server reports:

```text
Ollama cloud disabled: true
Listening on 127.0.0.1:11434
```

Keep this terminal running.

### 7. Start Harvey

Open another terminal in the repository root and activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
python -m sellbird.local_dashboard
```

Open the private dashboard link printed in the terminal.

The dashboard runs on:

```text
http://127.0.0.1:5555
```

Do not share the private authentication token.

## Using the Application

1. Register a business and generate its business profile.
2. Create one or more products.
3. Generate a separate ICP for each product.
4. Add a prospect under the selected product.
5. Collect permitted public website information or import existing evidence.
6. Generate prospect research and buying signals.
7. Generate a business problem statement.
8. Calculate a prospect score.
9. Generate a personalized outreach draft.
10. Classify a sample prospect reply.
11. Monitor AI jobs and retry failed tasks.

The restricted local dashboard generates drafts only. It does not automatically send emails or expose the original paid-service integrations.

## Eight AI Workflows

| Workflow | Implemented |
|---|---|
| Business profile generation | Yes |
| Product-specific ICP generation | Yes |
| Prospect research | Yes |
| Buying-signal classification | Yes |
| Problem statement generation | Yes |
| Personalized outreach generation | Yes |
| Prospect scoring | Yes |
| Reply classification | Yes |

## Local Inference and Cost

All AI inference in the restricted local application uses:

```text
http://127.0.0.1:11434
```

- Paid LLM API calls: None.
- Cloud inference fallback: None.
- Paid prospecting dependencies: None required.
- AI API keys: None required.
- Per-token inference charges: Zero.

Hardware, electricity, storage and internet access for initial downloads or public research are separate operating costs.

## Testing

The focused regression suite passed 136 tests. Following the final greeting normalization change, 53 relevant regression tests and all eight live AI workflows passed again.

Additional verification includes:

- Local embedding generation and semantic retrieval.
- SQLite result persistence.
- Hardware detection.
- Multi-product data isolation.
- Dashboard authentication.
- Ollama cloud-disable configuration.
- Ollama failure handling.
- Successful retry of a previously failed AI job.

### Run regression tests

```powershell
python -m pytest tests/test_hardware.py tests/test_ollama_runtime.py tests/test_brain_transport.py tests/test_local_store.py tests/test_local_intelligence.py tests/test_local_evidence.py tests/test_local_research.py tests/test_local_jobs.py tests/test_local_worker.py tests/test_local_api.py tests/test_local_dashboard.py -q --tb=short
```

### Run live AI verification

With Ollama running:

```powershell
python test_live_intelligence.py
```

### Run local RAG verification

```powershell
python test_offline_rag.py
```

### Run hardware detection

```powershell
python -m sellbird.hardware
```

Test logs are available in the `evidence/` directory.

## Security and Privacy

- Dashboard binds to the loopback interface.
- API access requires local authentication.
- Local inference uses a fixed loopback endpoint.
- No automatic cloud inference fallback.
- Public website research includes URL validation and robots.txt checks.
- Outreach messages require human review.
- Credentials, local databases and downloaded model weights should not be committed to GitHub.

## Known Limitations

- CPU inference can take approximately 30–60 seconds per AI task on the tested hardware.
- Model-generated statements and prospect scores require human verification.
- Public website collection requires internet access.
- The local worker executes AI jobs sequentially.
- The high-performance model recommendation has not been benchmarked.
- Demonstration sales records use fictional businesses.
- Automated email delivery is outside the restricted local application's scope.

## Upstream Attribution

This project extends Harvey, subsequently renamed Sellbird, originally developed by ethanplusai.

Upstream repository: https://github.com/ethanplusai/harvey

The original project license and attribution notices are preserved.

The previous upstream-oriented README is available at [docs/UPSTREAM_README.md](docs/UPSTREAM_README.md).

For this assignment, use `python -m sellbird.local_dashboard` rather than the legacy Sellbird dashboard or automation loop.

## License

This project retains the GNU Affero General Public License v3.0.

See [LICENSE](LICENSE) and [NOTICE](NOTICE) for licensing and attribution information.

## Technical Documentation

| Document | Description |
|---|---|
| [Architecture](docs/LOCAL_ARCHITECTURE.md) | System architecture and implementation |
| [Licensing](docs/LOCAL_LICENSES.md) | Model and dependency licenses |
| [Cost Statement](docs/LOCAL_COST.md) | Zero paid inference cost verification |
| [Testing Report](docs/LOCAL_TESTING.md) | Automated and live testing results |
| [Known Limitations](docs/LOCAL_LIMITATIONS.md) | Current limitations and future improvements |
| [Offline Verification](evidence/offline_verification.md) | Network-disconnected testing confirmation |
| [Original README](docs/UPSTREAM_README.md) | Archived upstream documentation |