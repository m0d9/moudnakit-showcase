# Architecture

MoudnaKit is a **modular monolith**:
- **one Python backend** serves the API and answers chats in-process;
- **a worker from the same image** ingests documents;
- **a scheduler** runs the periodic work.

Two front ends, a portal and an embeddable widget, talk to it over HTTP. Everything a buyer changes without code lives in a mounted `config/` folder: brand, plans and models.

This page describes the structure. It does not reproduce the kit's code.

## Why a modular monolith

A support SaaS sold to small teams has to be easy to run: one image, one Compose file, one VM. Splitting it into services would add network hops, deployments and failure modes without a matching benefit at this size.

The boundaries live **inside** the codebase instead:

| Package | Holds |
|---|---|
| `core/` | settings, the database session with row-level security, rate limits, errors, email |
| `modules/` | one folder per business area: auth, tenants, team, API keys, onboarding, documents, chat, billing, usage, audit, admin |
| `rag/` | document loaders, chunking, the vector store, retrieval, and the agent's graph |
| `providers/` | the adapters for chat models, embeddings, rerankers, storage and OCR |

## Ports and adapters at the edges

Every third-party service sits behind a **port**: a small protocol that the rest of the code depends on. Each vendor gets an **adapter** that implements it. The business code asks for "an embedding provider" or "a payment provider", never for a vendor SDK.

```mermaid
flowchart LR
  subgraph domain["Business code (modules/, rag/)"]
    chat["chat, documents,<br/>billing, ingestion"]
  end
  subgraph ports["Ports (protocols)"]
    pe["Embeddings"]
    pr["Reranker"]
    ps["Storage"]
    pp["Payments"]
    pm["Chat model"]
  end
  subgraph adapters["Adapters (chosen by configuration)"]
    ae["local ONNX · OpenAI · Gemini · Azure"]
    ar["local INT8 · Cohere · Voyage · none"]
    as["local volume · S3 · Azure Blob"]
    ap["Stripe"]
    am["Ollama · OpenAI · Anthropic · Gemini · Azure"]
  end
  chat --> pe & pr & ps & pp & pm
  pe --> ae
  pr --> ar
  ps --> as
  pp --> ap
  pm --> am
```

**Choosing an adapter is a configuration change, not a code change.** `config/models.yaml` holds named profiles, and an environment variable picks one per deployment. Switching from a local model to a cloud model, or from local storage to S3, needs no rebuild.

The shape of a port, as an illustration. These signatures were written for this page; the kit's own differ in detail.

```python
from typing import Protocol

class Reranker(Protocol):
    def rerank(self, query: str, passages: list[str]) -> list[float]:
        """One relevance score per passage, in the passages' order."""

class Storage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> None: ...
    def get(self, key: str) -> bytes: ...
    def delete(self, key: str) -> None: ...
```

## Boundaries enforced by tests

A rule that only lives in a document drifts, so the kit's test suite checks its boundaries.

- **The payment boundary:** a test parses every backend module with Python's `ast` module and fails if any file other than the Stripe adapter imports `stripe`. Another test checks that the adapter satisfies the payment port. Both run in CI on every push.
- **Tenant isolation:** integration tests call every route that takes an id, a workspace, a widget key or a search as one workspace, and assert that nothing from another workspace comes back (see [security.md](security.md)).
- **The API contract:** the OpenAPI document and the TypeScript client generated from it are checked in. CI fails if they drift from the code.

## Multi-tenancy

- **One database, row-level security on every tenant table.** Each request opens a transaction scoped to its workspace. PostgreSQL itself refuses rows from another workspace, even if a query forgets a filter.
- **Two database roles.** The API runs as a restricted role. Only the worker, the scheduler and the staff console use the system role, where they must.
- **Vectors.** One Qdrant collection per embedding model, with the workspace id on every point and a tenant index. Every search carries the workspace filter.

## The answer path

```mermaid
flowchart LR
  q["Question"] --> route["Route"]
  route -->|"documents"| rewrite["Rewrite<br/>(follow-ups)"]
  route -->|"small talk · handoff"| out["Reply"]
  rewrite --> retrieve["Retrieve<br/>dense + BM25 → fusion → rerank"]
  retrieve --> grade["Grade"]
  grade -->|"enough"| answer["Answer<br/>with citations"]
  grade -->|"not enough"| rewrite
  answer --> check["Check citations<br/>and what the answer may say"]
  check --> out
  grade -->|"still not enough"| abstain["Abstain<br/>or hand off"]
  abstain --> out
```

Every model step returns structured output, not free text, so the graph's decisions can be tested.

## Where the work runs

| Process | Does |
|---|---|
| API | requests, chat answers (retrieval, the reranker, the model call), streaming |
| Worker | document ingestion (loading, OCR, chunking, embedding), billing webhooks, erasures |
| Scheduler | the ingestion watchdog, quota reconciliation, usage roll-ups, lifecycle emails, purges |

Valkey serves as the job queue, the rate limiter (GCRA) and the quota counter. The quota counter uses atomic Lua scripts, so concurrent answers cannot overspend a plan.
