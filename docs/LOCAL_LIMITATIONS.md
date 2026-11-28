# Harvey — Known Limitations and Future Improvements

## 1. Overview

Harvey Local AI Sales Agent is a functional local-first sales intelligence application designed to demonstrate eight AI workflows without mandatory paid inference services.

The following limitations are documented to provide transparency about the current implementation.

## 2. Hardware and Performance

- CPU-based inference is slower than dedicated GPU inference.
- Qwen3:4b was tested on an Intel Core i5-1135G7 system with 16 GB RAM.
- Individual AI tasks can take several dozen seconds.
- The final eight-workflow test took approximately 6.56 minutes.
- Qwen3:8b is recommended for suitable higher-capacity systems but has not been benchmarked.
- Hardware recommendations are heuristic rather than performance guarantees.
- GPU detection is primarily designed for Windows.

## 3. AI Output Quality

- Smaller language models may produce incomplete or inaccurate information.
- Structured output validation improves reliability but does not guarantee factual accuracy.
- Generated business profiles and prospect research may contain unsupported assumptions.
- Prospect scores are indicative qualification estimates, not calibrated purchase probabilities.
- Buying signals do not establish confirmed purchasing intent.
- Generated outreach requires human review before use.
- Reply classification may misinterpret ambiguous messages.

## 4. Public Website Research

- Research is limited to accessible public website content.
- Website access restrictions and robots.txt policies are respected.
- JavaScript-heavy websites may not provide sufficient content through HTML extraction.
- Authentication-protected content is not supported by the local research collector.
- Comprehensive multi-page crawling and automatic prospect discovery are not implemented in the restricted dashboard.
- Public website information may be outdated or incomplete.

## 5. Local RAG

- Semantic retrieval uses the all-MiniLM-L6-v2 embedding model.
- Retrieval quality depends on the relevance and completeness of collected evidence.
- SQLite-based similarity search is intended for relatively small datasets.
- Previously indexed evidence may become stale.
- Evidence indexing and cached-text updates are not fully atomic.
- Retrieved evidence reduces hallucination risk but does not eliminate it.

## 6. Background Job Processing

- AI jobs execute sequentially to reduce memory pressure.
- Large job queues may experience significant waiting times.
- Failed jobs require manual retry.
- Interrupted running jobs are marked failed during worker recovery.
- Distributed workers and horizontal scaling are not implemented.
- Running jobs cannot currently be cancelled through the restricted dashboard.

## 7. Offline Operation

Local AI inference, semantic retrieval, SQLite storage and cached-data processing are designed to operate without internet access after initial setup.

Internet access is required for:

- Initial dependency installation.
- Initial model downloads.
- Collection of new public website information.
- Software and model updates.

Successful offline execution was demonstrated during developer-confirmed internet-disconnected testing. Independent network traffic auditing was not performed.

## 8. Outreach and Reply Processing

- Personalized outreach is generated as a draft.
- Automatic email sending is not enabled in the restricted dashboard.
- Live mailbox synchronization is not implemented in the restricted workflow.
- Reply classification operates on manually supplied reply text.
- Generated emails should be reviewed for factual accuracy, relevance and applicable communication requirements.

## 9. Security and Privacy

- The restricted dashboard is intended for local, single-user operation.
- Authentication uses a private dashboard token.
- The dashboard binds to the loopback interface.
- SQLite data is not encrypted by the application at rest.
- Enterprise role-based access control is not implemented.
- Public deployment requires additional security review and configuration.
- Comprehensive penetration testing has not been performed.

## 10. Licensing and Distribution

- The upstream AGPL-3.0-only license is preserved.
- Some inherited dependencies use non-permissive licenses.
- A comprehensive transitive dependency and training dataset licensing audit has not been performed.
- Model weights are downloaded separately rather than committed to the repository.

## 11. Testing Limitations

- Automated regression testing focuses on the local application and relevant inherited components.
- Some automated tests use mocked inference or research components.
- Real model inference has been tested separately.
- Demonstration workflows use fictional business and prospect records.
- Production-scale workloads have not been benchmarked.
- Installation on a separate clean machine has not been independently verified.
- A comprehensive network traffic audit has not been performed.

## 12. Future Improvements

| Priority | Improvement |
|---|---|
| High | Stronger evidence-grounded AI output validation |
| High | Improved prospect scoring calibration |
| High | Evidence refresh and stale-content management |
| High | Expanded automated integration testing |
| Medium | Job cancellation and improved queue management |
| Medium | Quantized model performance benchmarking |
| Medium | Improved semantic retrieval and indexing |
| Medium | Business and product editing capabilities |
| Medium | Database backup and export interface |
| Low | Optional GPU acceleration |
| Low | Larger-scale vector search |
| Low | Enterprise access controls |

## 13. Conclusion

The current implementation prioritizes functional local AI workflows, zero mandatory paid inference charges, transparent job execution and consumer-grade hardware compatibility.

It is an internship assignment implementation rather than a fully validated enterprise production platform.

Future development should focus on factual reliability, scalability, security and operational usability while preserving local-first inference.