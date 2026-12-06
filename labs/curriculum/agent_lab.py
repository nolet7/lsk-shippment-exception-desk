"""Compare scoped retrieval adapters and a deterministic workflow."""

import argparse
import json
import sqlite3
from contextlib import closing
from time import time

from labs.curriculum.retrieval import lexical
from src.rag.evidence import PROCEDURES

DOMAINS = {"billing", "freight"}


def direct(domain, question):
    if domain not in DOMAINS:
        raise ValueError("Unsupported review domain")
    code = lexical(domain, question)
    return {"code": code, "citation": PROCEDURES[code]["ref"] if code else None}


def langchain(domain, question):
    from langchain_core.tools import StructuredTool

    tool = StructuredTool.from_function(
        direct,
        name="retrieve_shipment_policy",
        description="Read approved policy within the selected review domain",
    )
    return tool.invoke({"domain": domain, "question": question})


def llamaindex(domain, question):
    from llama_index.core.retrievers import BaseRetriever
    from llama_index.core.schema import NodeWithScore, TextNode

    class PolicyRetriever(BaseRetriever):
        def _retrieve(self, query_bundle):
            result = direct(domain, query_bundle.query_str)
            if not result["code"]:
                return []
            return [
                NodeWithScore(
                    node=TextNode(text=PROCEDURES[result["code"]]["action"], metadata=result), score=1
                )
            ]

    found = PolicyRetriever().retrieve(question)
    return found[0].node.metadata if found else {"code": None, "citation": None}


def memory(path, *, subject, site, case, role, topic=None, now=None):
    """Store only the last topic, scoped to the authenticated identity supplied by the lab caller."""
    clock = time() if now is None else now
    scope = (subject, site, case, role)
    if not all(scope) or role not in DOMAINS:
        raise ValueError("Explicit subject, site, shipment and valid role required")
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS context(
            subject TEXT, site TEXT, shipment TEXT, role TEXT, topic TEXT, expires REAL,
            PRIMARY KEY(subject,site,shipment,role))""")
        db.execute("DELETE FROM context WHERE expires <= ?", (clock,))
        if topic is not None:
            if topic not in PROCEDURES or (topic == "FREIGHT") != (role == "freight"):
                raise ValueError("Topic is outside the role scope")
            db.execute("INSERT OR REPLACE INTO context VALUES (?,?,?,?,?,?)", (*scope, topic, clock + 300))
            return topic
        row = db.execute(
            "SELECT topic FROM context WHERE subject=? AND site=? AND shipment=? AND role=?", scope
        ).fetchone()
        return row[0] if row else None


def demo_ui():
    import gradio as gr

    def response(domain, question):
        yield "Searching the selected policy scope…"
        result = direct(domain, question)
        if result["code"] is None:
            yield "No eligible policy matched. Clarify the shipment question."
            return
        yield f"{result['citation']} · {PROCEDURES[result['code']]['action']}"

    return gr.Interface(
        response,
        [
            gr.Dropdown(sorted(DOMAINS), value="freight", label="Review scope"),
            gr.Textbox(label="Shipment question"),
        ],
        gr.Markdown(),
        title="LSK Policy Evaluation Lab",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backend", choices=("direct", "langchain", "llamaindex"), default="direct")
    parser.add_argument("--domain", choices=sorted(DOMAINS), default="freight")
    parser.add_argument("--question", default="What evidence supports the carrier invoice rate?")
    parser.add_argument("--gradio", action="store_true")
    args = parser.parse_args()
    if args.gradio:
        demo_ui().launch(server_name="127.0.0.1", share=False)
    else:
        print(
            json.dumps(
                {"direct": direct, "langchain": langchain, "llamaindex": llamaindex}[args.backend](
                    args.domain, args.question
                )
            )
        )
