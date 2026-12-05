"""Optional local Ollama semantic auditor; inference runs on the user's machine."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin
from urllib.request import Request, urlopen

from audit import parse_turns
from semantic_audit import INSTRUCTIONS, OUTPUT_SCHEMA, _review, validate_semantic_decision


def audit_call_ollama(call, policies, *, model=None, host=None, opener=None, timeout=180):
    """Audit one call through a local Ollama server and verify its evidence."""
    call_id = call.get("call_id") if isinstance(call, dict) else None
    transcript = call.get("transcript") if isinstance(call, dict) else None
    if not isinstance(call_id, str) or not call_id.strip():
        raise ValueError("call_id must be a non-empty string")
    if not isinstance(transcript, str) or not transcript.strip():
        return _review(call_id, "empty transcript")

    turns = parse_turns(transcript)
    agent_text = "\n".join(turn["text"] for turn in turns if turn["speaker"] == "agent")
    if not agent_text:
        return _review(call_id, "no agent turn found")

    selected_model = model or os.environ.get("OLLAMA_MODEL")
    selected_host = (host or os.environ.get("OLLAMA_HOST") or "http://localhost:11434").rstrip("/")
    if not selected_model:
        return _review(call_id, "local semantic backend requires OLLAMA_MODEL")

    policy_context = [
        {key: policy[key] for key in ("id", "name", "description", "severity")}
        for policy in policies
    ]
    request_body = {
        "model": selected_model,
        "messages": [
            {"role": "system", "content": INSTRUCTIONS},
            {"role": "user", "content": json.dumps({"turns": turns, "policies": policy_context}, ensure_ascii=False)},
        ],
        "format": OUTPUT_SCHEMA,
        "stream": False,
        "options": {"temperature": 0},
    }
    request = Request(
        urljoin(selected_host + "/", "api/chat"),
        data=json.dumps(request_body).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        send = opener or urlopen
        with send(request, timeout=timeout) as response:
            response_payload = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        return _review(call_id, f"local model returned HTTP {error.code}")
    except (URLError, TimeoutError, OSError):
        return _review(call_id, "local Ollama server unavailable")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return _review(call_id, "local model returned invalid JSON")

    message = response_payload.get("message") if isinstance(response_payload, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str):
        return _review(call_id, "local model response incomplete")
    try:
        decision = json.loads(content)
    except json.JSONDecodeError:
        return _review(call_id, "local model response did not match the required schema")
    return validate_semantic_decision(call_id, agent_text, policies, decision)
