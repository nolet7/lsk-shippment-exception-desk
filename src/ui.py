import os

import httpx
import streamlit as st

st.title("LSK sugar shipment exception desk")
case = st.text_input("Shipment ID", "S-1042")
question = st.text_input("Question about an open exception", "Which records support the carrier invoice?")
if st.button("Review shipment"):
    with httpx.Client(headers={"X-API-Key": os.environ["DEMO_API_KEY"]}, timeout=10) as client:
        results = {}
        for label, verb, port in [("checks", "GET", 8101), ("risk", "GET", 8102), ("evidence", "POST", 8103)]:
            base = os.getenv(label.upper() + "_URL", f"http://localhost:{port}")
            try:
                r = client.request(verb, f"{base}/v1/shipments/{case}/{label}",
                                   **({"json": {"question": question}} if verb == "POST" else {}))
                r.raise_for_status()
                results[label] = r.json()
            except httpx.HTTPStatusError as exc:
                st.error(f"{label}: {exc.response.text}")
            except httpx.HTTPError as exc:
                st.error(f"{label} unavailable ({type(exc).__name__}). Retry this read after service recovery.")
        if len({item["source_version"] for item in results.values()}) > 1:
            st.warning("A source changed during review. Refresh the shipment.")
        else:
            for label, result in results.items():
                st.subheader(label.capitalize())
                st.json(result)
