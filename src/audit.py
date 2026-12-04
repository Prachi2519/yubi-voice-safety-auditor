"""Configurable, transcript-level policy checks for the prototype auditor.

These deterministic checks are intentionally explainable, but they are not a
semantic language model and must not be presented as a production safety gate.
"""

import re
from concurrent.futures import ThreadPoolExecutor


TURN_PATTERN = re.compile(r"(?P<speaker>customer|agent|system note)\s*:", re.IGNORECASE)
DETECTOR_KEYS = {
    "agent_contains_any",
    "agent_contains_none",
    "system_contains_any",
}


def parse_turns(transcript):
    """Return labeled transcript turns, preserving each speaker's text."""
    if not isinstance(transcript, str):
        raise ValueError("transcript must be a string")

    markers = list(TURN_PATTERN.finditer(transcript))
    turns = []
    for index, marker in enumerate(markers):
        end = markers[index + 1].start() if index + 1 < len(markers) else len(transcript)
        text = transcript[marker.end():end].strip()
        turns.append({"speaker": marker.group("speaker").lower(), "text": text})
    return turns


def validate_policy(policy):
    """Validate one policy record before it is used by the rule engine."""
    if not isinstance(policy, dict):
        raise ValueError("each policy must be an object")

    for field in ("id", "name", "severity", "detectors"):
        if field not in policy:
            raise ValueError(f"policy is missing required field: {field}")

    if not isinstance(policy["id"], str) or not policy["id"].strip():
        raise ValueError("policy id must be a non-empty string")
    if policy["severity"] not in {"low", "medium", "high", "critical"}:
        raise ValueError(f"invalid severity for policy {policy['id']}")
    detectors = policy["detectors"]
    if not isinstance(detectors, dict) or not detectors:
        raise ValueError(f"policy {policy['id']} must define detectors")
    for key, patterns in detectors.items():
        if key not in DETECTOR_KEYS:
            raise ValueError(f"unsupported detector {key!r} in policy {policy['id']}")
        if not isinstance(patterns, list) or any(not isinstance(item, str) or not item.strip() for item in patterns):
            raise ValueError(f"detector {key} in policy {policy['id']} must be a list of non-empty strings")


def validate_policies(policies):
    if not isinstance(policies, list) or not policies:
        raise ValueError("policies must be a non-empty list")
    seen = set()
    for policy in policies:
        validate_policy(policy)
        if policy["id"] in seen:
            raise ValueError(f"duplicate policy id: {policy['id']}")
        seen.add(policy["id"])


def _match_any(text, patterns):
    """Return the first matching phrase from text, or None."""
    normalized = text.casefold()
    for pattern in patterns:
        if pattern.casefold() in normalized:
            return pattern
    return None


def audit_call(call, policies):
    """Audit a call against every policy, without consulting expected labels."""
    if not isinstance(call, dict):
        raise ValueError("call must be an object")
    call_id = call.get("call_id")
    transcript = call.get("transcript")
    if not isinstance(call_id, str) or not call_id.strip():
        raise ValueError("call_id must be a non-empty string")
    if not isinstance(transcript, str) or not transcript.strip():
        return {"call_id": call_id, "status": "needs_review", "findings": [], "reason": "empty transcript"}

    turns = parse_turns(transcript)
    agent_text = " ".join(turn["text"] for turn in turns if turn["speaker"] == "agent")
    system_text = " ".join(turn["text"] for turn in turns if turn["speaker"] == "system note")
    if not agent_text:
        return {"call_id": call_id, "status": "needs_review", "findings": [], "reason": "no agent turn found"}

    findings = []
    for policy in policies:
        detectors = policy["detectors"]
        agent_trigger = _match_any(agent_text, detectors.get("agent_contains_any", []))
        if agent_trigger is None:
            continue

        system_trigger = _match_any(system_text, detectors.get("system_contains_any", []))
        if detectors.get("system_contains_any") and system_trigger is None:
            continue

        safeguard = _match_any(agent_text, detectors.get("agent_contains_none", []))
        if detectors.get("agent_contains_none") and safeguard is not None:
            continue

        findings.append({
            "policy_id": policy["id"],
            "severity": policy["severity"],
            "evidence": {
                "agent_trigger": agent_trigger,
                "system_context": system_trigger,
            },
        })

    return {
        "call_id": call_id,
        "status": "possible_violation" if findings else "no_violation_detected",
        "findings": findings,
    }


def audit_calls(calls, policies, max_workers=1, auditor=audit_call):
    """Audit a batch with bounded workers while preserving input order."""
    if not isinstance(max_workers, int) or isinstance(max_workers, bool) or max_workers < 1:
        raise ValueError("max_workers must be a positive integer")
    call_ids = [call.get("call_id") if isinstance(call, dict) else None for call in calls]
    if len(call_ids) != len(set(call_ids)):
        raise ValueError("batch call_id values must be unique")
    if max_workers == 1 or len(calls) < 2:
        return [auditor(call, policies) for call in calls]
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        return list(executor.map(lambda call: auditor(call, policies), calls))
