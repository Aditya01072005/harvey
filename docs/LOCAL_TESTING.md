# Harvey — Testing and Verification Report

## 1. Testing Objective

The testing process verifies local AI inference, sales intelligence workflows, multi-product isolation, persistent storage, semantic retrieval, dashboard security and service failure recovery.

Testing includes automated regression tests, real local model inference and manual dashboard verification.

## 2. Test Environment

| Component | Configuration |
|---|---|
| Operating system | Windows 11 |
| Processor | Intel Core i5-1135G7 |
| RAM | 16 GB |
| Graphics | Intel Iris Xe |
| Python | 3.11.9 |
| Ollama | 0.40.18 |
| Language model | Qwen3:4b |
| Embedding model | all-MiniLM-L6-v2 |
| Inference device | CPU |
| Database | SQLite |

## 3. Automated Regression Testing

The focused application regression suite passed 136 tests in 14.37 seconds before the final outreach greeting correction.

Following that correction, 53 relevant regression tests passed in 7.80 seconds.

Test coverage includes:

- Hardware detection.
- Ollama runtime communication.
- Brain inference transport.
- Business and product storage.
- Product-specific prospect isolation.
- Structured AI output validation.
- Local evidence indexing.
- Public website research.
- Persistent job queue.
- Duplicate job prevention.
- Background worker execution.
- API authentication.
- Restricted dashboard routes.

### Regression Test Command

```powershell
python -m pytest tests/test_hardware.py tests/test_ollama_runtime.py tests/test_brain_transport.py tests/test_local_store.py tests/test_local_intelligence.py tests/test_local_evidence.py tests/test_local_research.py tests/test_local_jobs.py tests/test_local_worker.py tests/test_local_api.py tests/test_local_dashboard.py -q --tb=short
```

### Additional Validation

```powershell
node --check sellbird/web/local.js
git diff --check
```

Both checks passed during implementation verification.

## 4. Real AI Inference Testing

The final live test executed all eight mandatory AI workflows using Qwen3:4b through the local Ollama runtime.

The test used fictional demonstration businesses and prospects.

| Workflow | Execution time | Result |
|---|---:|---|
| Business profile | 40.87 seconds | Passed |
| Product ICP | 42.83 seconds | Passed |
| Prospect research | 54.89 seconds | Passed |
| Buying signals | 48.15 seconds | Passed |
| Problem statement | 54.73 seconds | Passed |
| Prospect scoring | 60.57 seconds | Passed |
| Personalized outreach | 51.11 seconds | Passed |
| Reply classification | 40.38 seconds | Passed |

### Final Results

- Passed: 8/8
- Failed: 0/8
- Total execution time: 393.52 seconds
- Generated prospect score: 83/100
- Reply classification: Interested
- Reply sentiment: Positive
- SQLite persistence: Verified

Evidence: `evidence/final_live_intelligence.txt`

Reproduction command:

```powershell
python test_live_intelligence.py
```

## 5. Local Inference Verification

Inference logs record:

- Model identifier.
- AI task.
- Agent identifier.
- Execution duration.
- Input token count.
- Output token count.
- Success or failure.

The live tests recorded successful HTTP requests to:

```text
http://127.0.0.1:11434/api/tags
http://127.0.0.1:11434/api/generate
```

Ollama was also started with cloud functionality disabled.

```powershell
$env:OLLAMA_NO_CLOUD = "1"
ollama serve
```

The startup logs confirmed:

```text
Ollama cloud disabled: true
```

## 6. Local RAG Verification

The local retrieval test verified:

- Loading the embedding model from local storage.
- CPU-based embedding generation.
- 384-dimensional embeddings.
- Evidence chunk persistence.
- Cosine similarity search.
- Evidence retrieval for prospect research.
- Evidence retrieval for buying-signal classification.

Result: Passed.

Evidence: `evidence/offline_rag_verified.txt`

Reproduction command:

```powershell
$env:HF_HUB_OFFLINE = "1"
$env:TRANSFORMERS_OFFLINE = "1"
python test_offline_rag.py
```

## 7. Offline Capability and Verification

The application is designed to perform AI inference, semantic retrieval, database operations and job execution without internet access after initial setup.

An additional eight-workflow test completed successfully in 377.07 seconds using the local Ollama endpoint.

Evidence: `evidence/offline_all_workflows.txt`

The developer confirmed that internet connectivity was manually disconnected during both the eight-workflow test and the local RAG test. Both tests passed successfully.

Supporting confirmation: evidence/offline_verification.md.

No independent network packet capture was collected.

### Physical Offline Reproduction Procedure

1. Download all required models and dependencies.
2. Start Ollama with cloud functionality disabled.
3. Set the Hugging Face and Transformers offline environment variables.
4. Disconnect Wi-Fi, Ethernet and other external internet connections.
5. Keep the local Ollama server running.
6. Execute the live intelligence test.
7. Execute the local RAG test.
8. Verify successful execution and persisted results.
9. Reconnect to the internet after testing.

This procedure distinguishes verified local inference from independently demonstrated network-disconnected operation.

## 8. Ollama Failure and Recovery

Manual failure testing was performed through the restricted dashboard.

Procedure:

1. Start the dashboard and Ollama.
2. Stop the Ollama server.
3. Verify that port 11434 is unavailable.
4. Submit an AI task.
5. Verify that the job is marked failed.
6. Restart Ollama.
7. Retry the failed job.
8. Verify successful completion.

Observed results:

| Verification | Result |
|---|---|
| Ollama service unavailable | Confirmed |
| AI job marked failed | Passed |
| Dashboard remained accessible | Passed |
| Retry option available | Passed |
| Successful retry | Passed |
| Retry attempt count | 2 |
| Final job status | Completed |

No cloud inference fallback was observed.

## 9. Multi-Product Verification

Two demonstration products were configured:

- Inventory Intelligence AI.
- Demand Forecast AI.

Separate product-specific ICPs were generated and displayed.

Prospect records and intelligence results were associated with the selected product.

Automated tests additionally verified product-scoped database operations.

## 10. Outreach Quality Correction

During live testing, the model generated an unresolved contact-name placeholder when the prospect had no contact name.

A deterministic greeting normalization step was implemented.

Expected behavior:

- Known contact: Personalized first-name greeting.
- Unknown contact: Neutral professional greeting.

The final live test generated the greeting `Hello,` for a prospect with an empty contact name.

The corrected output was successfully persisted in SQLite.

## 11. Evidence Files

| File | Purpose |
|---|---|
| `offline_inference.txt` | Initial local inference verification |
| `live_intelligence_before_fix.txt` | Initial AI workflow testing |
| `live_intelligence_after_fix.txt` | Structured output improvements |
| `live_quality.txt` | AI output quality checks |
| `live_research.txt` | Public website research verification |
| `live_worker.txt` | Persistent worker verification |
| `offline_rag.txt` | Initial local RAG integration |
| `offline_all_workflows.txt` | Eight-workflow local execution |
| `offline_rag_verified.txt` | Additional local RAG verification |
| `final_live_intelligence.txt` | Final eight-workflow verification |

## 12. Testing Limitations

- The reported regression count covers the focused application suite, not the entire inherited repository.
- Some automated tests use mocked components; real inference is verified separately.
- Live AI tests use fictional sales records.
- AI-generated claims and scores may contain unsupported assumptions.
- The high-performance Qwen3:8b recommendation was not benchmarked.
- A clean installation on a separate machine has not been verified.
- Existing logs do not independently prove complete network disconnection.
- No comprehensive network traffic or electricity consumption audit was performed.

## 13. Conclusion

The restricted local application successfully demonstrated all eight mandatory AI sales workflows, local semantic retrieval, persistent storage, multi-product operation and recovery from local inference service failure.

The results establish functional local AI execution on consumer-grade CPU hardware, subject to the documented verification limitations.