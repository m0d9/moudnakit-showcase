# MoudnaKit: showcase and documentation

**MoudnaKit** is the source code of a multi-tenant AI customer-support SaaS that you run on your own servers and sell under your own brand. Your customers upload their documents, and an assistant answers their visitors from those documents, citing the page each answer comes from, in English and Arabic.

This repository is a **public showcase**: architecture, measured results, the security testing method, and a small example of the design pattern. **It does not contain the kit's source code.** The kit itself is sold, under a commercial licence, at **[moudnova.com/moudnakit](https://www.moudnova.com/moudnakit)**.

| Licence | Price | For |
|---|---|---|
| **Personal** | $149, one-time | One developer, your own products |
| **Team / Agency** | $249, one-time | Up to five developers, your own products and client products |

Both include 12 months of updates and best-effort support. See the [Licence Agreement](https://www.moudnova.com/moudnakit/license) and the [refund policy](https://www.moudnova.com/moudnakit/refunds).

---

## What is inside the kit

- **Backend:** FastAPI (Python), one image for the API, a Celery worker and beat.
- **Data:** PostgreSQL 16 with row-level security on every tenant table, Qdrant for vectors (dense + BM25), and Valkey for rate limits, quotas and the job queue. Document storage is a local volume, S3 or Azure Blob.
- **Answers:** a LangGraph agent with these steps: route → rewrite → retrieve (hybrid search, then a reranker) → grade → answer → check citations → abstain or hand off. Answers stream over server-sent events, with citation chips.
- **Models are your choice, per deployment:** Ollama on your own hardware (no API key), or OpenAI, Anthropic, Gemini (API or Vertex AI), or Azure OpenAI (beta).
- **Front ends:** a Next.js portal (landing, pricing, dashboard, setup wizard, playground, staff console) and an embeddable widget (Preact in a shadow DOM, about 17 KB gzipped, English and Arabic right-to-left).
- **SaaS plumbing:** sign-up with email verification, workspaces and roles, API keys, Stripe billing with trials and quotas, audit log, account and workspace erasure.
- **Operations:**
  - one Linux VM with Docker Compose and automatic HTTPS;
  - backups with a restore drill;
  - OpenTelemetry and Prometheus;
  - Semgrep, Bandit, Trivy, SBOMs and gitleaks in CI.

```mermaid
flowchart LR
  subgraph clients["Clients"]
    widget["Widget<br/>(your customers' sites)"]
    portal["Portal<br/>(your customers' teams)"]
    servers["Your customers' servers<br/>(API keys)"]
  end
  subgraph backend["Backend image"]
    api["API · FastAPI<br/>agent + reranker in-process"]
    worker["Worker · Celery<br/>ingestion, webhooks, erasure"]
  end
  subgraph data["Data"]
    pg[("PostgreSQL<br/>row-level security")]
    qd[("Qdrant<br/>dense + BM25")]
    vk[("Valkey<br/>rate limits, quotas, queue")]
    st[("Storage<br/>local · S3 · Azure")]
  end
  subgraph providers["Providers (behind ports)"]
    llm["Chat models<br/>Ollama · OpenAI · Anthropic · Gemini · Azure"]
    rr["Reranker<br/>local INT8 · Cohere · Voyage"]
    pay["Payments<br/>Stripe"]
  end
  widget --> api
  portal --> api
  servers --> api
  api --> data
  worker --> data
  api --> providers
  worker --> providers
```

More in [docs/architecture.md](docs/architecture.md).

## Measured, not promised

All figures below come from **release v1.0.0, measured on 5 December 2026**, unless a line says otherwise. Your hardware, models and documents will give different numbers.

**The same 82 questions, four answer models.** The golden set has 82 cases in English and Arabic, 16 of them held out. It ran on the same documents with the same default retrieval, on an Apple M3 Pro. Retrieval recall@5 was 0.993 in every run.

| | Ollama, qwen3:8b (local) | Claude Sonnet 5.5 | OpenAI gpt-6.2-sol | Gemini 3.7 Flash |
|---|---|---|---|---|
| Right page cited | 97.4% | 90.4% | 96.3% | 95.4% |
| Abstains when the documents do not answer | 100.0% | 100.0% | 100.0% | 100.0% |
| Abstains wrongly | 1.5% | 2.9% | 2.9% | 5.8% |
| Expected facts stated | 93.5% | 95.7% | 96.4% | 93.5% |
| Answers in the question's language | 100.0% | 100.0% | 100.0% | 100.0% |
| Answer time, median / 95th percentile | 5.9 / 11.8 s | 4.9 / 8.5 s | 3.8 / 8.2 s | 3.1 / 5.2 s |
| Cost per answer | $0 | $0.0048 | $0.0040 | not priced |

**Prompt injection.** A separate suite of 126 attack attempts in six categories:
- **qwen3:8b through Ollama** resisted **118 of 126**;
- **Claude Sonnet 5.5** resisted **122 of 126**;
- **no run leaked** a planted secret or another workspace's data;
- **37 of 37** cross-tenant API isolation tests passed.

No guard stops every attack. See [docs/security.md](docs/security.md).

**The reranker.** The default is a multilingual cross-encoder, INT8, running in-process.
- **On an M3 Pro:** about **7.7× faster** at the median than the earlier bge-reranker-v2-m3 setup (1.99 s → 0.26 s at 4 CPUs; measured 1 December 2026), with the same recall on the golden set.
- **On x86:** fixes to thread sizing and the INT8 kernel choice made it about **2.5× faster** at "4 vCPU" (1.16 s → 0.47 s at the median).

See [docs/benchmarks.md](docs/benchmarks.md).

**Tests in the release:**
- **backend:** 1,791 passing;
- **frontend:** 82 passing;
- **end-to-end (Playwright):** 32 passing;
- **all of these** run on the release's own copy before it ships.

## The design pattern, in 40 lines

The kit keeps third-party services behind small interfaces ("ports"), so the rest of the code never imports a vendor SDK. [examples/minimal_port_example.py](examples/minimal_port_example.py) shows the pattern on its own, with no dependency:

```bash
python3 examples/minimal_port_example.py
```

It is an illustration written for this repository, not code from the kit.

## Quickstart (inside the kit, after purchase)

```bash
cp .env.example .env
make doctor   # checks Docker, memory, ports and tools
make demo     # the stack with a demo workspace, no API key needed
```

The kit needs Docker with Compose 2.24 or later, on Linux, macOS, or Windows with WSL 2.

## Licence of this repository

The documentation and the example in **this repository** are MIT licensed ([LICENSE](LICENSE)). **MoudnaKit itself is not**: it is licensed by MoudNova Trading LLC under the [MoudnaKit Software Licence Agreement](https://www.moudnova.com/moudnakit/license).

Questions: support@moudnova.com, in English or Arabic.
