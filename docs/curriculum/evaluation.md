# ML, NLP and retrieval evaluation

Run these with the root requirements:

```bash
python -m labs.curriculum.ml --output /tmp/lsk-ml
python -m labs.curriculum.nlp
python -m labs.curriculum.retrieval
python -m unittest discover -s tests -p test_curriculum_evaluation.py -v
```

The ML exercise separates train, tuning and held-out test rows. It compares logistic regression with earliest-cutoff-first at the same review capacity, reports ranking and calibration metrics, and produces a JSON model artifact with feature order and training-data digest. K-means segments synthetic feature profiles. A separate two-state Q-learning simulation compares proactive and regular review under a synthetic backlog reward. None of these results establishes client accuracy.

Install `labs/curriculum/requirements-evaluation.txt` for the optional adapters:

| Tool | How it is exercised |
|---|---|
| MLflow | Add `--mlflow` to the ML command to log metrics, parameters and the portable JSON artifact. Registry promotion and replacing the live scorer remain controlled release work. |
| Hugging Face Transformers and Torch | `python -m labs.curriculum.nlp --transformers` runs pretrained classification, extractive QA and summarization. Download occurs on first run. Compare exact fields and check summary claims against the note manually. The numeric check alone does not establish faithfulness. |
| FAISS and Sentence Transformers | `python -m labs.retrieval.evaluate` compares lexical, dense, hybrid and reranked retrieval in the existing lab. Embeddings represent text; the cross-encoder jointly scores the question and each candidate. Pretrained weights provide transfer learning without training a transformer from scratch. |
| Chroma | `python -m labs.curriculum.retrieval --backend chroma` uses ephemeral collections for vector search. |
| Pinecone | Use a dedicated disposable cosine index and set `PINECONE_API_KEY`, `PINECONE_HOST` and `PINECONE_DIMENSION` (at least 512 recommended). Run with `--backend pinecone`. Each query uses a generated namespace and clears its own synthetic vectors. |

The live app remains on its reviewed retrieval path. This comparison uses identical TF-IDF features for Chroma and Pinecone to compare storage/search behavior, plus the separate FAISS transformer experiment for semantic retrieval. Track refusal cases, paraphrases and revision conflicts before proposing a live index change.
