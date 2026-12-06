"""Classify a carrier note, extract source spans and summarize the dispute."""

import argparse
import json
import re
from pathlib import Path

FIXTURES = Path(__file__).resolve().parents[2] / "data" / "curriculum_carrier_notes.json"
LABELS = ["accessorial", "duplicate", "rate mismatch"]


def baseline(text):
    label = next(
        (
            label
            for marker, label in zip(("accessorial", "duplicate", "wrong flat rate"), LABELS, strict=True)
            if marker in text.lower()
        ),
        "needs review",
    )
    invoice = re.search(r"\bFI-\d+\b", text)
    amount = re.search(r"\b(\d+) USD\b", text)
    return {
        "label": label,
        "invoice": invoice[0] if invoice else "",
        "amount": amount[1] if amount else "",
        "summary": text.partition(".")[0] + ".",
    }


def models():
    from transformers import pipeline

    classify = pipeline("zero-shot-classification", model="facebook/bart-large-mnli")
    extract = pipeline("question-answering", model="distilbert-base-cased-distilled-squad")
    summarize = pipeline("summarization", model="sshleifer/distilbart-cnn-12-6")

    def analyze(note):
        invoice = extract(question="What is the invoice identifier?", context=note)
        amount = extract(question="What numeric amount was charged in USD?", context=note)
        return {
            "label": classify(note, LABELS)["labels"][0],
            "invoice": note[invoice["start"] : invoice["end"]],
            "amount": re.sub(r"[^0-9.]", "", note[amount["start"] : amount["end"]]),
            "summary": summarize(note, max_length=45, min_length=6, do_sample=False)[0]["summary_text"],
        }

    return analyze


def evaluate(analyze):
    rows = json.loads(FIXTURES.read_text())
    for row in rows:
        result = analyze(row["text"])
        yield {
            "predicted": result,
            "reference_summary": row["reference"],
            "matches": {field: result[field] == row[field] for field in ("label", "invoice", "amount")},
            "numeric_claims_in_source": set(re.findall(r"\d+", result["summary"])).issubset(
                re.findall(r"\d+", row["text"])
            ),
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transformers", action="store_true")
    args = parser.parse_args()
    print(json.dumps(list(evaluate(models() if args.transformers else baseline)), indent=2))
