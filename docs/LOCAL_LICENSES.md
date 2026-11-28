# Harvey — Model and Dependency Licensing

## 1. Project License

This project extends Harvey/Sellbird, originally developed by ethanplusai.

The application retains the upstream GNU Affero General Public License v3.0 (AGPL-3.0-only).

The original LICENSE and NOTICE files are preserved. The project is not relicensed under MIT or Apache-2.0.

Upstream repository: https://github.com/ethanplusai/harvey

## 2. AI Models

| Model | Purpose | License |
|---|---|---|
| Qwen3:4b | Standard local language model | Apache-2.0 |
| all-MiniLM-L6-v2 | Local semantic embeddings | Apache-2.0 |

### Qwen3:4b

- Developer: Alibaba Cloud / Qwen Team
- Runtime: Ollama
- Execution: Local CPU inference
- License: Apache-2.0
- License verified directly from the installed model.

Verification command:

```powershell
ollama show qwen3:4b --license
```

Model source: https://ollama.com/library/qwen3

Qwen3:8b is a hardware-based recommendation for higher-capacity systems. It is not required for the application and was not tested during development.

### all-MiniLM-L6-v2

- Publisher: Sentence Transformers
- Purpose: Semantic text embeddings
- Embedding dimensions: 384
- Execution: Local CPU inference
- License: Apache-2.0

Official model card:

https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2

The model is downloaded during initial setup and subsequently loaded from local storage.

## 3. Runtime and Database

| Component | Tested version | License |
|---|---|---|
| Python | 3.11.9 | PSF License |
| Ollama | 0.40.18 | MIT |
| SQLite | Python-bundled runtime | Public domain |

Official references:

- Python: https://docs.python.org/3/license.html
- Ollama: https://github.com/ollama/ollama/blob/main/LICENSE
- SQLite: https://www.sqlite.org/copyright.html

## 4. Core Python Dependencies

The following versions and license declarations were collected directly from the development environment using Python package metadata.

| Dependency | Installed version | Declared license |
|---|---|---|
| FastAPI | 0.165.0 | MIT |
| Uvicorn | 0.54.0 | BSD-3-Clause |
| aiosqlite | 0.22.1 | MIT |
| HTTPX | 0.29.0 | BSD-3-Clause |
| BeautifulSoup4 | 4.15.0 | MIT |
| Sentence Transformers | 6.3.0 | Apache-2.0 |
| psutil | 7.2.2 | BSD-3-Clause |
| Pydantic | 2.14.4 | MIT |
| PyYAML | 6.0.4 | MIT |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| Transformers | 5.24.1 | Apache-2.0 |
| Hugging Face Hub | 2.5.0 | Apache-2.0 |
| SciPy | 1.17.1 | BSD family, according to package metadata |
| scikit-learn | 1.9.1 | BSD-3-Clause |

### PyTorch

Installed version: `2.15.0+cpu`

Declared license expression:

```text
Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND
BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND
ISC AND MIT AND Zlib
```

The installed distribution includes components covered by multiple licenses. The complete declared expression is retained rather than simplifying it to a single license.

Official repository: https://github.com/pytorch/pytorch

### NumPy

Installed version: `2.4.6`

Declared license expression:

```text
BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0
```

Official repository: https://github.com/numpy/numpy

## 5. Inherited Platform Dependencies

These dependencies are retained from the original Harvey/Sellbird platform.

| Dependency | Installed version | Declared license |
|---|---|---|
| Playwright | 1.65.2 | Apache-2.0 |
| dnspython | 2.9.2 | ISC |
| aiosmtplib | 5.1.3 | MIT |
| keyring | 25.7.0 | MIT |
| pystray | 0.19.5 | LGPLv3 |
| Pillow | 11.3.0 | MIT-CMU |
| pytz | 2026.6 | MIT |
| MCP | 2.3.0 | MIT |

The restricted local dashboard does not require paid email services, cloud AI agents or paid prospecting integrations.

The presence of inherited dependencies does not imply that all corresponding integrations are active in the restricted application.

## 6. Development and Testing Dependencies

| Dependency | Installed version | Declared license |
|---|---|---|
| pytest | 8.4.2 | MIT |
| pytest-asyncio | 0.26.0 | Apache-2.0 |

## 7. License Selection Rationale

The project uses openly available models and software to support local execution without mandatory paid subscriptions.

The selected language and embedding models use Apache-2.0. Most core application dependencies use permissive MIT, BSD or Apache licenses.

The inherited application remains under AGPL-3.0-only, and the inherited pystray dependency uses LGPLv3. Their respective licensing obligations must be respected.

## 8. Distribution Considerations

- Preserve the upstream LICENSE and NOTICE files.
- Retain applicable third-party copyright and attribution notices.
- Make corresponding source code available as required by AGPL-3.0 when distributing the modified application.
- Observe applicable source-access obligations for modified AGPL software offered over a network.
- Download model weights separately during installation.
- Do not redistribute credentials, private databases or authentication tokens.
- Review additional third-party notices before distributing packaged binaries.

## 9. Verification Method

Python dependency versions and license declarations were collected using:

```python
from importlib.metadata import metadata, version
```

License information was obtained from:

- License-Expression metadata.
- License metadata.
- License classifiers where necessary.
- Official model cards.
- Ollama's installed model license output.
- Official upstream license repositories.

## 10. Audit Scope

This document records the principal models, runtimes, direct dependencies and selected transitive dependencies used in the development environment.

It is not an exhaustive software bill of materials or independent legal audit.

Exact transitive dependency notices, training dataset licensing, bundled binary components and model revision hashes have not been comprehensively audited.

The project does not claim that all components are covered by a single permissive license.