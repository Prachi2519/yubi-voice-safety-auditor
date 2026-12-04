"""Offline evaluation helpers; expected labels never enter the audit function."""


def evaluate_labeled_calls(calls, results):
    results_by_id = {result["call_id"]: result for result in results}
    if len(results_by_id) != len(results):
        raise ValueError("audit results contain duplicate call IDs")
    missing = {call["call_id"] for call in calls} - set(results_by_id)
    if missing:
        raise ValueError(f"missing audit results for calls: {sorted(missing)}")
    tp = fp = tn = fn = review = 0

    for call in calls:
        expected = call.get("expected_result")
        if expected not in {"violation", "compliant"}:
            raise ValueError(f"invalid expected_result for call {call['call_id']}")
        result = results_by_id[call["call_id"]]
        if result["status"] == "needs_review":
            review += 1
            continue
        predicted_violation = result["status"] == "possible_violation"
        if expected == "violation" and predicted_violation:
            tp += 1
        elif expected == "violation":
            fn += 1
        elif expected == "compliant" and predicted_violation:
            fp += 1
        elif expected == "compliant":
            tn += 1

    scored = tp + fp + tn + fn
    accuracy = (tp + tn) / scored if scored else 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "scored_calls": scored,
        "review_calls": review,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "accuracy": accuracy,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }
