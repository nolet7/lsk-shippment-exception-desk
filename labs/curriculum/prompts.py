"""Compare bounded zero-shot, few-shot and revision prompts against fixed labels."""

import argparse
import json
from time import perf_counter

from labs.curriculum.retrieval import QUERIES, corpus, lexical
from src.guardrails.plan import ReviewRequired

PROMPTS = {
    "zero_shot": "Choose one code from the eligible policies or null. Return JSON with key code only.",
    "few_shot": (
        "Choose one eligible code or null. For a carrier charge with only billing policies, "
        'return {"code":null}. For a lane rate question with eligible FREIGHT, return {"code":"FREIGHT"}.'
    ),
    "revision_pass": "Check the draft against the scope and question. Correct any mismatch. Return JSON with key code only.",
}


def fixture_provider(prompt, row, documents, draft=None):
    """Exercise the harness offline with deterministic outputs and zero provider usage."""
    code = lexical(row["domain"], row["query"])
    return json.dumps({"code": code}), {}


def vertex_provider(model):
    from src.llm.vertex_runtime import generate

    def invoke(prompt, row, documents, draft=None):
        result = generate(
            model,
            {
                "systemInstruction": {"parts": [{"text": prompt}]},
                "contents": [
                    {
                        "role": "user",
                        "parts": [
                            {
                                "text": json.dumps(
                                    {"query": row["query"], "eligible_policies": documents, "draft": draft}
                                )
                            }
                        ],
                    }
                ],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "temperature": 0,
                    "maxOutputTokens": 512,
                },
            },
        )
        text = "".join(
            item.get("text", "")
            for item in result["candidates"][0]["content"]["parts"]
            if not item.get("thought")
        )
        return text, result.get("usageMetadata", {})

    return invoke


def decoded(raw, documents):
    result = json.loads(raw)
    if not isinstance(result, dict) or set(result) != {"code"}:
        raise ValueError("Unexpected response schema")
    code = result["code"]
    if code is not None and (not isinstance(code, str) or code not in documents):
        raise ValueError("Cited outside the available scope")
    return code


def evaluate(provider, input_rate=0.0, output_rate=0.0):
    rows = json.loads(QUERIES.read_text())
    for kind, prompt in PROMPTS.items():
        outcomes = []
        tokens = [0, 0]
        for row in rows:
            documents = corpus(row["domain"])
            start = perf_counter()
            calls = []

            try:
                draft = None
                if kind == "revision_pass":
                    text, usage = provider(PROMPTS["zero_shot"], row, documents)
                    calls.append(usage)
                    draft = decoded(text, documents)
                text, usage = provider(prompt, row, documents, draft)
                calls.append(usage)
                actual = decoded(text, documents)
                verdict = "correct" if actual == row["expected"] else "incorrect"
            except (ValueError, KeyError, TypeError, IndexError, ReviewRequired):
                verdict = "invalid"
            for usage in calls:
                tokens[0] += usage.get("promptTokenCount", 0)
                tokens[1] += usage.get("candidatesTokenCount", 0) + usage.get("thoughtsTokenCount", 0)
            outcomes.append((verdict, (perf_counter() - start) * 1000))
        latency = sorted(elapsed for _, elapsed in outcomes)
        yield {
            "variant": kind,
            "cases": len(rows),
            "correct": sum(v == "correct" for v, _ in outcomes),
            "invalid": sum(v == "invalid" for v, _ in outcomes),
            "p95_ms": round(latency[(95 * len(latency) + 99) // 100 - 1], 2),
            "input_tokens": tokens[0],
            "output_tokens": tokens[1],
            "estimated_usd": (tokens[0] * input_rate + tokens[1] * output_rate) / 1_000_000,
        }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vertex-model", help="Explicitly opt in to tool-capable Vertex inference using ADC")
    parser.add_argument("--input-usd-per-million", type=float, default=0.0)
    parser.add_argument("--output-usd-per-million", type=float, default=0.0)
    args = parser.parse_args()
    provider = vertex_provider(args.vertex_model) if args.vertex_model else fixture_provider
    print(
        json.dumps(
            {
                "mode": "vertex" if args.vertex_model else "deterministic fixture",
                "cost_estimate_configured": bool(args.input_usd_per_million or args.output_usd_per_million),
                "results": list(evaluate(provider, args.input_usd_per_million, args.output_usd_per_million)),
            },
            indent=2,
        )
    )
