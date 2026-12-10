# Copyright (c) 2026 Mahmoud Abdelaziz. MIT License (see LICENSE).
"""Domain -> Port -> Adapter, in miniature: the domain code depends on a protocol, never a vendor."""
import re
from dataclasses import dataclass
from typing import Protocol


class Reranker(Protocol):  # the port: what the domain needs, nothing more
    def scores(self, query: str, passages: list[str]) -> list[float]: ...


class WordOverlapReranker:  # an adapter: swap in an ONNX model or a rerank API here
    def scores(self, query: str, passages: list[str]) -> list[float]:
        words = lambda text: {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 3}
        q = words(query)
        return [len(q & words(p)) / (len(q) or 1) for p in passages]


@dataclass
class AnswerService:  # the domain: knows the port, not the adapter
    reranker: Reranker
    min_score: float = 0.3

    def best_passage(self, query: str, passages: list[str]) -> str | None:
        ranked = sorted(zip(self.reranker.scores(query, passages), passages), reverse=True)
        score, passage = ranked[0] if ranked else (0.0, None)
        return passage if score >= self.min_score else None  # below the cut-off: abstain


if __name__ == "__main__":
    docs = ["Returns are accepted within 30 days.", "The warranty lasts one year.", "We ship to Canada."]
    service = AnswerService(reranker=WordOverlapReranker())  # wiring happens at the edge
    for question in ("How long is the warranty?", "Do you sell gift cards?"):
        print(f"{question} -> {service.best_passage(question, docs) or 'The documents do not say.'}")
