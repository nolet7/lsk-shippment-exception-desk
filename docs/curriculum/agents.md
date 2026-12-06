# Agent patterns, scoped memory and interactive UI

```bash
python -m labs.curriculum.agent_lab
python -m labs.curriculum.prompts
python -m unittest discover -s tests -p test_curriculum_agents.py -v
```

Install `labs/curriculum/requirements-agents.txt` for the optional adapters. Run `python -m labs.curriculum.agent_lab --backend langchain` and repeat with `--backend llamaindex`. LangChain registers an explicit structured tool, LlamaIndex exposes a retriever with citation metadata, and the direct path establishes a deterministic baseline. All three use the same scope and scorer. Compare dependencies, tracing and tool validation before adding orchestration to a workflow whose answer already comes from a fixed rule.

Run `python -m labs.curriculum.agent_lab --gradio` for a local streamed progress-and-answer UI. It streams server-generated stages and a cited answer, rather than provider tokens. Reuse the question to exercise the same interface on a retry. The existing Streamlit workshop and desk remain available.

The SQLite memory exercise stores only the last approved topic for one user, site, case and role for five minutes. It is a lab adapter that expects the caller to supply a verified identity. It does not change enterprise role authorization or retain chat text.

The prompt harness compares a zero-shot system instruction, few-shot examples and an explicit draft/revision pass. The offline fixture checks the harness, not relative prompt quality. For live evaluation install the enterprise requirements, configure ADC, project and Vertex location, and pass `--vertex-model APPROVED_MODEL`. Supply your approved input/output price rates if you want a cost estimate. Use synthetic data and capture validity, decision correctness, tokens, estimated cost and p95 latency. Inspect traceable tool actions in the existing desk rather than logging private reasoning.

Run Black on the lab Python while developing, and use Ruff for lint and pytest or unittest for behavior. Existing workflows gate Ruff and tests. The old runtime is not reformatted as part of the lab.
