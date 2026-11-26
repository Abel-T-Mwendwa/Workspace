#!/usr/bin/env python3
"""Print focused CSS metrics for one or more stylesheets."""

import re
import sys
from pathlib import Path


HEX_COLOR = re.compile(r"#(?:[0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})\b", re.IGNORECASE)
MEDIA_QUERY = re.compile(r"@media\b([^{}]*)\{", re.IGNORECASE)
WIDTH_VALUE = re.compile(r"\b(?:min|max)-width\s*:\s*(\d+(?:\.\d+)?)px", re.IGNORECASE)


def css_metrics(path):
    source = path.read_text(encoding="utf-8")
    media_queries = MEDIA_QUERY.findall(source)
    widths = sorted(
        {match.group(1) for query in media_queries for match in WIDTH_VALUE.finditer(query)},
        key=float,
    )
    return {
        "file": str(path),
        "lines": len(source.splitlines()),
        "bytes": path.stat().st_size,
        "hex": len({color.lower() for color in HEX_COLOR.findall(source)}),
        "important": len(re.findall(r"!important\b", source, re.IGNORECASE)),
        "has": len(re.findall(r":has\s*\(", source, re.IGNORECASE)),
        "nth-child": len(re.findall(r":nth-child\s*\(", source, re.IGNORECASE)),
        "media": len(media_queries),
        "widths": ", ".join(f"{width}px" for width in widths) or "—",
    }


def main(argv):
    if not argv:
        print("Usage: python dev/css_metrics.py <stylesheet.css> [stylesheet.css ...]", file=sys.stderr)
        return 2

    metrics = [css_metrics(Path(argument)) for argument in argv]
    headers = ("File", "Lines", "Bytes", "Hex", "!important", ":has(", "nth-child", "@media", "Media widths")
    rows = [
        (
            item["file"],
            str(item["lines"]),
            str(item["bytes"]),
            str(item["hex"]),
            str(item["important"]),
            str(item["has"]),
            str(item["nth-child"]),
            str(item["media"]),
            item["widths"],
        )
        for item in metrics
    ]
    widths = [max(len(headers[index]), *(len(row[index]) for row in rows)) for index in range(len(headers))]
    print(" | ".join(headers[index].ljust(widths[index]) for index in range(len(headers))))
    print("-+-".join("-" * width for width in widths))
    for row in rows:
        print(" | ".join(row[index].ljust(widths[index]) for index in range(len(headers))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
