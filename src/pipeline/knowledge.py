"""Lexical index of approved, versioned training policy passages."""
from functools import lru_cache

from sklearn.feature_extraction.text import TfidfVectorizer

from src.pipeline.evidence import PROCEDURES


@lru_cache(maxsize=8)
def index(domain, code):
    doc = PROCEDURES.get(code, {})
    passages = doc.get("passages", [])
    if doc.get("domain") != domain or not passages:
        return None
    vectorizer = TfidfVectorizer(stop_words="english", ngram_range=(1, 2))
    vectors = vectorizer.fit_transform(p["text"] for p in passages)
    return passages, vectorizer, vectors


def retrieve(domain, code, query):
    scoped = index(domain, code)
    if scoped is None:
        return []
    passages, vectorizer, vectors = scoped
    scores = (vectors @ vectorizer.transform([query]).T).toarray().ravel()
    ranked = sorted(range(len(passages)), key=lambda i: -scores[i])
    return [passages[i] for i in ranked[:2] if scores[i] > 0]
