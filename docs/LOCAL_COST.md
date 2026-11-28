# Harvey — Zero Paid Inference Cost Statement

## 1. Objective

The restricted Harvey Local AI Sales Agent is designed to operate without paid AI APIs, cloud inference subscriptions or paid prospecting services.

All eight AI sales intelligence workflows use locally installed models.

## 2. Cost Breakdown

| Component | Technology | Mandatory service cost |
|---|---|---|
| Language model | Qwen3:4b | $0 |
| Inference runtime | Ollama | $0 |
| Embedding model | all-MiniLM-L6-v2 | $0 |
| Embedding framework | Sentence Transformers | $0 |
| Database | SQLite | $0 |
| Backend | FastAPI | $0 |
| Frontend | HTML, CSS, JavaScript | $0 |
| Public website research | HTTPX and BeautifulSoup | $0 in service fees |
| Hardware detection | psutil | $0 |
| Job scheduling | Local Python worker | $0 |
| Paid AI API subscriptions | Not required | $0 |
| Paid prospecting services | Not required | $0 |

**Total mandatory paid software and inference service cost: $0.**

## 3. Local Inference

The application communicates with Ollama through the fixed loopback endpoint:

`http://127.0.0.1:11434`

The default language model is `qwen3:4b`.

No external LLM provider is required. The restricted application does not require OpenAI, Anthropic, Gemini, Claude Code or Codex subscriptions.

Token counts recorded in inference logs are diagnostic measurements, not billing records.

## 4. Cloud Inference Prevention

Ollama is started with:

```powershell
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

The server startup logs confirmed that Ollama cloud functionality was disabled.

Additional safeguards include:

- Fixed local inference endpoint.
- Local model availability validation.
- No automatic cloud inference fallback.
- Local embedding model loading.
- Persistent job failure reporting.
- Manual retry after service recovery.

If Ollama becomes unavailable, affected AI jobs fail with an error rather than switching to a paid provider.

## 5. Prospect Research Costs

The restricted application supports public website research and previously collected evidence.

Website collection uses HTTPX and BeautifulSoup without requiring a paid enrichment API.

Cached evidence is stored in SQLite and searched using local embeddings.

Paid prospecting platforms such as Apollo, ZoomInfo, Clearbit and Clay are not required.

Public website collection remains subject to website access policies, robots.txt restrictions and applicable privacy requirements.

## 6. Development and Runtime Separation

Development tools and coding assistants are separate from application runtime dependencies.

The submitted application does not require GitHub Copilot or another coding assistant to perform its AI sales workflows.

## 7. Verification Evidence

The final live intelligence test demonstrated:

- Eight successful AI workflows.
- Zero failed workflows.
- Local Qwen3:4b inference.
- HTTP requests to the local Ollama endpoint.
- Successful persistence of generated results.
- Total execution time of 393.52 seconds.

Supporting evidence:

- `evidence/final_live_intelligence.txt`
- `evidence/offline_all_workflows.txt`
- `evidence/offline_rag_verified.txt`
- `evidence/live_worker.txt`

Local endpoint logs establish local inference execution. They do not independently constitute a complete network traffic audit.

## 8. Operating Cost Exclusions

Zero paid inference cost does not mean zero total operating cost.

The following costs are excluded:

- Computer hardware.
- Electricity consumption.
- Internet access.
- Storage capacity.
- Initial dependency and model downloads.
- Maintenance and development time.

No electricity consumption benchmark was performed.

## 9. Conclusion

The restricted Harvey application provides local AI sales intelligence without mandatory paid inference APIs, token charges, cloud AI subscriptions or paid prospecting services.

Its operational design prioritizes local execution, predictable software costs, transparent inference logging and independence from commercial AI service providers.