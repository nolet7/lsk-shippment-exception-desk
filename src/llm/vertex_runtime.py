"""Native Gemini calls on Vertex AI using Application Default Credentials."""
import json
import os
import re
from uuid import uuid4

from src.guardrails.plan import ReviewRequired


def generate(model, payload):
    import google.auth
    from google.auth.exceptions import GoogleAuthError
    from google.auth.transport.requests import AuthorizedSession
    from requests import RequestException

    project = os.getenv("GOOGLE_CLOUD_PROJECT", "")
    region = os.getenv("VERTEX_LOCATION", "us-central1")
    if (not re.fullmatch(r"[a-z0-9-]+", project) or not re.fullmatch(r"[a-z0-9-]+", region)
            or not re.fullmatch(r"[a-zA-Z0-9._-]+", model)):
        raise ReviewRequired("Vertex AI project, location or model configuration is invalid.")
    hostname = "aiplatform.googleapis.com" if region == "global" else f"{region}-aiplatform.googleapis.com"
    url = (f"https://{hostname}/v1/projects/{project}/locations/{region}/"
           f"publishers/google/models/{model}:generateContent")
    try:
        credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        with AuthorizedSession(credentials) as session:
            response = session.post(url, json=payload, timeout=8)
            response.raise_for_status()
            return response.json()
    except (GoogleAuthError, RequestException, ValueError) as exc:
        raise ReviewRequired("Vertex AI request failed. Showing local evidence.") from exc


def step(model, messages, tools, choice):
    contents = []
    calls_by_id = {}
    for message in messages[1:]:
        role = message["role"]
        if role == "assistant":
            contents.append(message["vertex_content"])
            vertices = (part["functionCall"] for part in message["vertex_content"]["parts"] if "functionCall" in part)
            calls_by_id.update((call["id"], vertex) for call, vertex in zip(message["tool_calls"], vertices, strict=True))
        elif role == "tool":
            call = calls_by_id[message["tool_call_id"]]
            result = {"name": call["name"], "response": json.loads(message["content"])}
            if "id" in call:
                result["id"] = call["id"]
            part = {"functionResponse": result}
            if contents[-1]["role"] == "user":
                contents[-1]["parts"].append(part)
            else:
                contents.append({"role": "user", "parts": [part]})
        else:
            contents.append({"role": "user", "parts": [{"text": message["content"]}]})
    functions = [tool["function"] for tool in tools]
    response = generate(model, {
        "systemInstruction": {"parts": [{"text": messages[0]["content"]}]},
        "contents": contents,
        "tools": [{"functionDeclarations": functions}],
        "toolConfig": {"functionCallingConfig": {"mode": "ANY" if choice == "required" else "NONE"}},
        "generationConfig": {"temperature": 0, "maxOutputTokens": 768},
    })
    candidate = response["candidates"][0]
    content = candidate["content"]
    calls = [{"id": part["functionCall"].get("id") or uuid4().hex, "type": "function",
              "function": {"name": part["functionCall"]["name"],
                           "arguments": json.dumps(part["functionCall"].get("args") or {})}}
             for part in content["parts"] if "functionCall" in part]
    text = "".join(part.get("text", "") for part in content["parts"] if not part.get("thought"))
    reason = ("tool_calls" if calls else "stop") if candidate.get("finishReason") == "STOP" else "incomplete"
    return {"id": response.get("responseId"), "model": response.get("modelVersion") or model,
            "choices": [{"finish_reason": reason, "message": {"role": "assistant", "content": text,
                         "tool_calls": calls, "vertex_content": content}}]}
