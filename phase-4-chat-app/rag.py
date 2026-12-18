"""Retrieval-Augmented Generation helpers — the two functions you implement."""

from __future__ import annotations


def rank_topk(tfidf_rows: list[tuple[str, int, float]], k: int = 3) -> list[int]:
    """Rank documents for a query and return the top-k ``doc_id``s (best first)."""
    if not tfidf_rows or k <= 0:
        return []

    scores: dict[int, float] = {}
    for _term, doc_id, tfidf in tfidf_rows:
        scores[doc_id] = scores.get(doc_id, 0.0) + float(tfidf)

    ranked = sorted(scores.items(), key=lambda item: (-item[1], item[0]))
    return [doc_id for doc_id, _score in ranked[:k]]


def build_rag_prompt(query: str, context_texts: list[str]) -> str:
    """Build the model prompt: prepend the retrieved context, then the user's query."""
    joined_context = "\n\n".join(context_texts)
    if joined_context:
        return f"Context:\n{joined_context}\n\nUser: {query}\nAssistant:\n"
    return f"Context:\n\nUser: {query}\nAssistant:\n"
