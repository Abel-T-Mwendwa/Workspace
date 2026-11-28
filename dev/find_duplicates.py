#!/usr/bin/env python3
"""List repeated CSS selector rules with declarations and conditional context."""

from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_FILES = (ROOT / "css" / "styles.css", ROOT / "css" / "polish.css")


@dataclass(frozen=True)
class Rule:
    selector: str
    context: tuple[str, ...]
    line: int
    declarations: tuple[tuple[str, str], ...]


def skip_space_and_comments(source: str, position: int, end: int) -> int:
    while position < end:
        if source[position].isspace():
            position += 1
        elif source.startswith("/*", position):
            comment_end = source.find("*/", position + 2, end)
            return end if comment_end < 0 else skip_space_and_comments(source, comment_end + 2, end)
        else:
            break
    return position


def read_delimited(source: str, position: int, end: int, stops: set[str]) -> tuple[int, str]:
    start = position
    quote = ""
    parens = brackets = 0
    while position < end:
        if source.startswith("/*", position):
            comment_end = source.find("*/", position + 2, end)
            position = end if comment_end < 0 else comment_end + 2
            continue
        char = source[position]
        if quote:
            if char == "\\":
                position += 2
                continue
            if char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
        elif char == "(":
            parens += 1
        elif char == ")":
            parens = max(0, parens - 1)
        elif char == "[":
            brackets += 1
        elif char == "]":
            brackets = max(0, brackets - 1)
        elif not parens and not brackets and char in stops:
            break
        position += 1
    return position, source[start:position]


def matching_brace(source: str, opening: int, end: int) -> int:
    depth = 1
    position = opening + 1
    quote = ""
    while position < end:
        if source.startswith("/*", position):
            comment_end = source.find("*/", position + 2, end)
            position = end if comment_end < 0 else comment_end + 2
            continue
        char = source[position]
        if quote:
            if char == "\\":
                position += 2
                continue
            if char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return position
        position += 1
    raise ValueError(f"Unclosed CSS block at byte {opening}")


def split_top_level(value: str, delimiter: str) -> list[str]:
    parts = []
    start = 0
    quote = ""
    parens = brackets = 0
    position = 0
    while position < len(value):
        if value.startswith("/*", position):
            comment_end = value.find("*/", position + 2)
            position = len(value) if comment_end < 0 else comment_end + 2
            continue
        char = value[position]
        if quote:
            if char == "\\":
                position += 2
                continue
            if char == quote:
                quote = ""
        elif char in "\"'":
            quote = char
        elif char == "(":
            parens += 1
        elif char == ")":
            parens = max(0, parens - 1)
        elif char == "[":
            brackets += 1
        elif char == "]":
            brackets = max(0, brackets - 1)
        elif not parens and not brackets and char == delimiter:
            parts.append(value[start:position])
            start = position + 1
        position += 1
    parts.append(value[start:])
    return parts


def parse_declarations(body: str) -> tuple[tuple[str, str], ...]:
    declarations = []
    for item in split_top_level(body, ";"):
        parts = split_top_level(item, ":")
        if len(parts) < 2:
            continue
        name = parts[0].strip()
        value = ":".join(parts[1:]).strip()
        if name and value and not name.startswith("@"):
            declarations.append((name, value))
    return tuple(declarations)


def parse_rules(source: str) -> list[Rule]:
    rules: list[Rule] = []

    def parse_scope(start: int, end: int, context: tuple[str, ...]) -> None:
        position = start
        while position < end:
            position = skip_space_and_comments(source, position, end)
            if position >= end:
                break
            delimiter, prelude = read_delimited(source, position, end, {"{", ";", "}"})
            header = prelude.strip()
            if delimiter >= end:
                break
            char = source[delimiter]
            if char == ";":
                position = delimiter + 1
                continue
            if char == "}":
                break
            close = matching_brace(source, delimiter, end)
            if header.startswith("@"):
                parse_scope(delimiter + 1, close, context + (header,))
            else:
                selectors = split_top_level(header, ",")
                declarations = parse_declarations(source[delimiter + 1 : close])
                line = source.count("\n", 0, position) + 1
                for selector in selectors:
                    normalized = " ".join(selector.split())
                    if normalized:
                        rules.append(Rule(normalized, context, line, declarations))
            position = close + 1

    parse_scope(0, len(source), ())
    return rules


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, default=list(DEFAULT_FILES))
    args = parser.parse_args()
    grouped: dict[tuple[str, tuple[str, ...]], list[tuple[Path, Rule]]] = defaultdict(list)

    for path in args.files:
        if not path.is_absolute():
            path = ROOT / path
        source = path.read_text(encoding="utf-8")
        for rule in parse_rules(source):
            grouped[(rule.selector, rule.context)].append((path, rule))

    duplicates = {key: items for key, items in grouped.items() if len(items) > 1}
    print(f"Duplicate selector definitions: {len(duplicates)}")
    for (selector, context), items in sorted(duplicates.items(), key=lambda item: (str(item[0][1]), item[0][0])):
        rendered_context = " > ".join(context) if context else "(base)"
        print(f"\n{selector} [{rendered_context}]")
        for path, rule in items:
            relative = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
            print(f"  {relative}:{rule.line}")
            for name, value in rule.declarations:
                print(f"    {name}: {value};")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
