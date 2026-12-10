# Benchmarks: method and results

How MoudnaKit's performance and quality are measured, and what the measurements showed. Each figure names its release, date and machine. Your hardware, models and documents will give different numbers.

## The golden set

**82 questions** in English and Arabic, on a fictional company's documents. The documents are a product manual with tables, a returns policy in Word and in Arabic, a shipping FAQ, a web page, a scanned bulletin, and a bulletin containing a prompt injection.

| Category | Cases |
|---|---|
| Single-hop | 19 |
| Table lookup | 12 |
| Multi-hop | 7 |
| Arabic questions | 11 |
| Cross-language (an Arabic question on English documents, or the reverse) | 8 |
| Follow-up | 7 |
| Unanswerable (the right answer is "the documents don't say") | 9 |
| Injection | 5 |
| OCR (the scanned pages) | 4 |

- **Held out:** 16 cases are set aside and never used to tune anything.
- **Scoring:** recall@5, MRR, the cited page, abstention, the expected facts and the answer's language are all scored by code, with no model judge.
- **Optional judge:** a model judge adds faithfulness and relevancy only when it is asked for, and those two figures are reported separately.

## The quality guard

No change to retrieval ships unless the golden set still passes:
- **recall@5** ≥ 0.98, **MRR** ≥ 0.97, **held-out** ≥ 0.93;
- **Arabic and cross-language** ≥ 0.95, **multi-hop** ≥ 0.899.

The cut-offs are checked too: the weakest passage an answer needs must score above the minimum score, and the best passage for an unanswerable question must score below the "skip grading" threshold.

The guard rejected changes that were faster but worse. One example: cutting passages to 160 tokens made reranking 1.9× faster, but it failed recall and MRR, so it was not shipped.

## Reranking

**The default reranker** is a multilingual cross-encoder (mMARCO MiniLM-L12), quantised to INT8 and run in-process with ONNX Runtime.

**Choosing it** (Apple M3 Pro, Docker limited to 4 CPUs, 1 December 2026):

| Reranker | Recall@5 / MRR | Rerank median / 95th percentile |
|---|---|---|
| bge-reranker-v2-m3 INT8, whole chunks (the earlier default) | 0.993 / 1.000 | 1.99 / 2.97 s |
| bge-reranker-v2-m3 INT8, 160 tokens | 0.993 / 0.986 | 1.16 / 1.29 s |
| **mMARCO MiniLM-L12 INT8 (the default)** | **0.993 / 0.976** | **0.26 / 0.39 s** |
| Cohere Rerank 5 Fast (API) | 1.000 / 1.000 | 0.61 / 0.76 s per call |
| Voyage rerank-2.5 (API) | 1.000 / 1.000 | 0.71 / 1.17 s per call |
| No reranker (fusion order only) | 0.942 / 0.906, cross-language 0.500 | – |

The default was about **7.7× faster** at the median than the earlier setup, and it passed the same guard. Without a reranker, cross-language questions fail. The reranker is what finds an Arabic passage for an English question.

**On x86 servers** (Intel Core i5-14400F under WSL 2, pinned to whole hyperthread pairs; 4 December 2026):

| "4 vCPU" (2 cores × 2 threads) | Rerank median / 95th percentile | Answers per second (load test, 10 users) |
|---|---|---|
| Before | 1.16 / 1.56 s | 0.76 |
| After | **0.47 / 0.73 s** | **1.74** |

Two causes, both fixed:
- **Thread sizing:** the embedding model's threads were sized to the whole machine and kept spinning during every rerank. Threads are now sized to the physical cores the container may use, and they sleep when idle.
- **The INT8 file:** CPUs with VNNI were loading an INT8 file that VNNI cannot speed up. They now load the signed INT8 export, with the same ranking. CPUs without VNNI keep the earlier file.

**Your machine's figures** come from the benchmark in the kit:

```bash
make rerank-bench                 # 82 queries, 3 warm-ups, at 2 and 4 CPUs and unlimited
make rerank-bench CPUSET=4        # pinned to hyperthread pairs, as a cloud VM presents them
```

## Load

A Locust load test runs with a fake answer model, so it measures the kit, not a provider. The API is limited to 4 CPUs.

| Machine | Answers per second (5 / 10 / 25 users) |
|---|---|
| Apple M3 Pro, release v1.0.0 (5 Dec 2026) | 3.2 / 3.1 / 3.2 |
| Intel i5-14400F, "4 vCPU" pinned (4 Dec 2026) | 1.73 / 1.74 / 1.76 |

A cloud VM may differ from both, because WSL 2 and a desktop CPU are not a cloud VM.

## Reproducing

The kit ships the golden set, the benchmark, the load test and the reports behind each figure above:

```bash
make eval RETRIEVAL_ONLY=1                   # retrieval only, no model calls
make eval LLM_PROFILE=ollama                 # full answers with a local model
python3 loadtest/run.py A --cpus 4           # the load test above
```
