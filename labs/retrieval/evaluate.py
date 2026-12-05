"""Evaluate eligible procedure retrieval on a tiny labeled synthetic development set."""
import json
from pathlib import Path

import faiss
import numpy as np
from sentence_transformers import CrossEncoder, SentenceTransformer
from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = Path(__file__).resolve().parents[2]
QUERIES = [
    ("FREIGHT", ["PRICE", "FREIGHT"], "The haulier charged above the agreed lane tariff."),
    ("TICKET", ["PRICE", "TICKET"], "The weigh slip never arrived."),
    ("WEIGHT", ["WEIGHT", "FREIGHT"], "The measured payload disagrees with dispatch."),
    ("PRICE", ["PRICE", "TICKET"], "The customer's price per tonne differs from the signed agreement."),
]


def main():
    procedures = json.loads((ROOT / "data/procedures.json").read_text())
    encoder = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2")
    reranker = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")
    hits = dict.fromkeys(("lexical", "dense", "hybrid", "reranked"), 0)
    for expected, codes, question in QUERIES:
        passages = [procedures[code]["action"] for code in codes]
        lexical = TfidfVectorizer(stop_words="english")
        terms = lexical.fit_transform(passages)
        word_scores = (terms @ lexical.transform([question]).T).toarray().ravel()
        vectors = encoder.encode(passages, normalize_embeddings=True).astype("float32")
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        query = encoder.encode([question], normalize_embeddings=True).astype("float32")
        scores, positions = index.search(query, len(codes))
        dense = np.empty(len(codes))
        dense[positions[0]] = scores[0]
        combined = 0.5 * word_scores + 0.5 * dense
        candidates = np.argsort(-combined)[:2]
        rerank = reranker.predict([(question, passages[i]) for i in candidates])
        choices = (word_scores.argmax(), dense.argmax(), combined.argmax(), candidates[np.argmax(rerank)])
        for method, choice in zip(hits, choices):
            hits[method] += int(codes[choice] == expected)
        print(expected, "->", procedures[codes[choices[-1]]]["ref"])
    for method, count in hits.items():
        print(f"{method} top-1 accuracy: {count}/{len(QUERIES)}")


if __name__ == "__main__":
    main()
