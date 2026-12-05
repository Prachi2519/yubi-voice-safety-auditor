"""Line-oriented streaming runner with bounded memory and duplicate protection."""

import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path

from audit import audit_call


def run_jsonl_stream(input_stream, output_stream, policies, *, auditor=audit_call):
    """Audit one JSON call per input line and emit one JSON result per line.

    Records are handled incrementally. Duplicate IDs are checked in a temporary
    disk-backed SQLite index so the in-memory set does not grow with the stream.
    """
    processed = 0
    with tempfile.TemporaryDirectory(prefix="voice-auditor-") as temporary_directory:
        database_path = Path(temporary_directory) / "seen.sqlite3"
        with closing(sqlite3.connect(database_path)) as connection:
            with connection:
                connection.execute("CREATE TABLE seen_ids (call_id TEXT PRIMARY KEY)")
                for line_number, line in enumerate(input_stream, start=1):
                    if not line.strip():
                        continue
                    try:
                        call = json.loads(line)
                    except json.JSONDecodeError as error:
                        raise ValueError(f"invalid JSON on input line {line_number}: {error.msg}") from error
                    if not isinstance(call, dict):
                        raise ValueError(f"input line {line_number} must contain a JSON object")
                    call_id = call.get("call_id")
                    if not isinstance(call_id, str) or not call_id.strip():
                        raise ValueError(f"input line {line_number} must include a non-empty call_id")
                    try:
                        connection.execute("INSERT INTO seen_ids(call_id) VALUES (?)", (call_id,))
                    except sqlite3.IntegrityError as error:
                        raise ValueError(f"duplicate call_id on input line {line_number}: {call_id}") from error
                    result = auditor(call, policies)
                    output_stream.write(json.dumps(result, ensure_ascii=False) + "\n")
                    output_stream.flush()
                    processed += 1
    return processed
