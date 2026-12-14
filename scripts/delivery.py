"""Read back a delivered report and compare it with freshly derived public data."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import tempfile

from fulltext import list_requests
from geography import write_geography
from reconcile import write_report


def verify_delivery(root, html, data, review, requests, pending):
    html = Path(html)
    if not html.is_file():
        raise ValueError(f"Missing {html}. Build the report first")
    text = html.read_text(encoding="utf-8")
    marker = "\nconst DATA="
    if text.count(marker) != 1:
        raise ValueError("Expected one report data block")
    actual, _ = json.JSONDecoder().raw_decode(text.split(marker, 1)[1].lstrip())
    if not isinstance(actual, dict):
        raise ValueError("Invalid report data")
    expected = json.loads(json.dumps(data))
    # --no-map is an optional presentation choice, independent of the audited counts.
    if actual.get("mapEnabled") is False:
        expected["mapEnabled"] = False
    mismatch = ["HTML."+key for key in sorted(set(actual) | set(expected))
                if key not in actual or key not in expected or actual[key] != expected[key]]
    with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
        stage = Path(tmp)
        if review["active"]:
            write_report(stage, review)
        else:
            write_geography(stage, review["geography"])
        if (root/"fulltext_requests.json").is_file():
            list_requests(stage, requests, pending, quiet=True)
        for src in sorted((stage/"out").rglob("*")):
            if not src.is_file():
                continue
            rel = src.relative_to(stage/"out")
            dest = (html.parent if rel.parts[0] == "fulltext" else root/"out")/rel
            if not dest.is_file() or src.read_bytes() != dest.read_bytes():
                mismatch.append(str(rel))
    if mismatch:
        raise ValueError("Missing or stale delivery data. Rebuild and verify " + ", ".join(mismatch))
