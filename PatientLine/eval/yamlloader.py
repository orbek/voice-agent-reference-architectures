"""YAML loading for the eval, with a dependency-free fallback.

Prefers PyYAML when present. When it is not, a small block-style parser handles the
constrained subset used by `scenarios.yaml`: nested mappings, block sequences, inline
flow mappings `{a: b, c: d}`, inline flow sequences `[a, b]`, comments, and scalars
(quoted strings, ints, bools, null). This keeps the safety-critical eval runnable with
zero third-party installs (assumption A12).
"""

from __future__ import annotations

from typing import Any


def load(text: str) -> Any:
    try:
        import yaml  # type: ignore
        return yaml.safe_load(text)
    except Exception:
        return _fallback_load(text)


# --------------------------------------------------------------------------------------
def _scalar(tok: str) -> Any:
    tok = tok.strip()
    if tok == "" or tok in ("null", "~", "None"):
        return None
    if tok in ("true", "True"):
        return True
    if tok in ("false", "False"):
        return False
    if (tok[0] == '"' and tok[-1] == '"') or (tok[0] == "'" and tok[-1] == "'"):
        return tok[1:-1]
    try:
        return int(tok)
    except ValueError:
        pass
    try:
        return float(tok)
    except ValueError:
        pass
    return tok


def _split_flow(s: str) -> list[str]:
    """Split a flow collection body on top-level commas (respect quotes/brackets)."""
    parts, depth, buf, quote = [], 0, [], None
    for ch in s:
        if quote:
            buf.append(ch)
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
            buf.append(ch)
        elif ch in "{[":
            depth += 1
            buf.append(ch)
        elif ch in "}]":
            depth -= 1
            buf.append(ch)
        elif ch == "," and depth == 0:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    if buf:
        parts.append("".join(buf))
    return [p.strip() for p in parts if p.strip() != ""]


def _parse_value(tok: str) -> Any:
    tok = tok.strip()
    if tok.startswith("{") and tok.endswith("}"):
        out: dict[str, Any] = {}
        for item in _split_flow(tok[1:-1]):
            k, _, v = item.partition(":")
            out[_scalar(k)] = _parse_value(v.strip())
        return out
    if tok.startswith("[") and tok.endswith("]"):
        return [_parse_value(x) for x in _split_flow(tok[1:-1])]
    return _scalar(tok)


def _strip_comment(line: str) -> str:
    out, quote = [], None
    for ch in line:
        if quote:
            out.append(ch)
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
            out.append(ch)
        elif ch == "#":
            break
        else:
            out.append(ch)
    return "".join(out).rstrip()


def _fallback_load(text: str) -> Any:
    lines = []
    for raw in text.splitlines():
        s = _strip_comment(raw)
        if s.strip() == "":
            continue
        indent = len(s) - len(s.lstrip(" "))
        lines.append((indent, s.strip()))
    pos = [0]

    def parse_block(min_indent: int) -> Any:
        if pos[0] >= len(lines):
            return None
        indent, content = lines[pos[0]]
        if content.startswith("- "):
            return parse_seq(indent)
        return parse_map(indent)

    def parse_seq(indent: int) -> list:
        items: list[Any] = []
        while pos[0] < len(lines):
            cur_indent, content = lines[pos[0]]
            if cur_indent != indent or not content.startswith("- "):
                break
            rest = content[2:].strip()
            pos[0] += 1
            if ":" in rest and not (rest.startswith("{") or rest.startswith("[")):
                # inline first key of a mapping item; re-inject as a map line
                lines.insert(pos[0], (indent + 2, rest))
                items.append(parse_map(indent + 2))
            else:
                items.append(_parse_value(rest))
        return items

    def parse_map(indent: int) -> dict:
        out: dict[str, Any] = {}
        while pos[0] < len(lines):
            cur_indent, content = lines[pos[0]]
            if cur_indent != indent or content.startswith("- "):
                break
            key, _, val = content.partition(":")
            key = _scalar(key.strip())
            val = val.strip()
            pos[0] += 1
            if val == "":
                # nested block (map or seq) at greater indent, else null
                if pos[0] < len(lines) and lines[pos[0]][0] > indent:
                    out[key] = parse_block(indent + 1)
                else:
                    out[key] = None
            else:
                out[key] = _parse_value(val)
        return out

    return parse_block(0)
