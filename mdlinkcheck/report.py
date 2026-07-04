"""Report rendering: frozen JSON schema and human-readable text."""

import json

from mdlinkcheck.model import Report


def to_json(r: Report) -> str:
    return json.dumps(
        {
            "files_scanned": r.files_scanned,
            "links_checked": r.links_checked,
            "links_skipped": r.links_skipped,
            "broken": [
                {"file": b.file, "line": b.line, "target": b.target, "reason": b.reason}
                for b in r.broken
            ],
        },
        indent=2,
    )


def to_human(r: Report) -> str:
    lines = [
        f"mdlinkcheck: {r.files_scanned} files scanned, "
        f"{r.links_checked} links checked, {r.links_skipped} skipped, "
        f"{len(r.broken)} broken"
    ]
    if r.broken:
        lines.append("")
        for b in r.broken:
            lines.append(f"  {b.file}:{b.line}  {b.target}  [{b.reason}]")
    return "\n".join(lines)
