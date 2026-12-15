"""Search an OpenAPI or Swagger spec for what a thread is about (M8 step 8d, docs/PLAN.md section 23).

The evidence agent's ``search_spec`` tool, and code's check that the reference lacked a fact when
the thread was opened and still does. A spec becomes a list of entries:

- **operations**, named ``GET /forms/{id}``, with their summary and description;
- **parameters**, named ``GET /forms/{id} parameter page``, path-level ones under each operation;
- **fields** of request and response bodies, named as the scorer names them
  (:mod:`docscout.analyze.apitypes.openapi`): ``Submission.data`` for a schema in components or
  definitions, ``POST /forms request.name`` for one written inline.

Each entry keeps its description, whether it has an example, and its enum values, so code can tell
which kind of fact is documented: a meaning or format needs a description, an example needs an
example, possible values need a description or an enum.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import unquote

from docscout.analyze.apitypes.openapi import EXAMPLE_KEYS, HTTP_METHODS, Resolver, has_example, parse_spec

MAX_ENTRIES = 20_000  # entries kept from one spec, whatever its size
MAX_NODES = 50_000  # schema nodes walked for fields
DESCRIPTION_CHARS = 600  # kept per entry; tools show less

FACTS = ("meaning", "format", "values", "example", "behavior", "how_to", "name", "other")


@dataclass
class Entry:
    kind: str  # "operation", "parameter" or "field"
    name: str
    description: str = ""
    example: bool = False
    values: list[str] = field(default_factory=list)  # enum values, the first 12
    owner: str = ""  # the operation a parameter belongs to, or the schema a field belongs to
    words: frozenset[str] = frozenset()  # of the name, description and values
    name_words: frozenset[str] = frozenset()

    def documents(self, fact: str) -> bool:
        """Whether the entry carries the kind of fact asked about. Only a check that something
        is there: whether it says the right thing is the model's answer, checked by quote."""
        if fact == "example":
            return self.example
        if fact == "values":
            return bool(self.values) or bool(self.description)
        return bool(self.description)


@dataclass
class SpecIndex:
    title: str
    version: str
    operations: int
    entries: list[Entry]

    def search(self, words: str, limit: int = 8) -> list[Entry]:
        """Entries matching the words, the best first: a word in the name counts 3, in the
        description 1, and each word counts once."""
        wanted = [w for w in tokens(words) if len(w) > 1]
        if not wanted:
            return []
        scored = []
        for e in self.entries:
            score = sum(3 if w in e.name_words else 1 if w in e.words else 0 for w in dict.fromkeys(wanted))
            if score:
                matched = sum(1 for w in dict.fromkeys(wanted) if w in e.words)
                scored.append((-score, -matched, _KIND_ORDER.get(e.kind, 3), len(e.name), e.name, e))
        scored.sort(key=lambda s: s[:5])
        return [s[-1] for s in scored[:limit]]

    def find(self, name: str) -> Entry | None:
        """The entry with this exact name (case and spacing aside), or the only one whose name
        ends with it ("data" for "Submission.data" is too vague when several fields are named data)."""
        key = _norm_name(name)
        if not key:
            return None
        exact = [e for e in self.entries if _norm_name(e.name) == key]
        if exact:
            return exact[0]
        ends = [e for e in self.entries if _norm_name(e.name).endswith(("." + key, " " + key))]
        return ends[0] if len(ends) == 1 else None


_KIND_ORDER = {"operation": 0, "parameter": 1, "field": 2}
_CAMEL = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_SPLIT = re.compile(r"[^a-z0-9]+")


def tokens(text: str) -> set[str]:
    """Lowercase words, with camelCase and snake_case split, and each name kept whole too."""
    out: set[str] = set()
    for raw in re.split(r"\s+", str(text or "")):
        if not raw:
            continue
        whole = _SPLIT.sub("", raw.lower())
        if whole:
            out.add(whole)
        out.update(w for w in _SPLIT.split(_CAMEL.sub(" ", raw).lower()) if w)
    return out


def _norm_name(name: str) -> str:
    return " ".join(str(name or "").replace("`", "").split()).strip().lower()


def _text(value: Any) -> str:
    return " ".join(value.split())[:DESCRIPTION_CHARS] if isinstance(value, str) else ""


def _description(node: dict[str, Any]) -> str:
    return " ".join(t for t in (_text(node.get("summary")), _text(node.get("description")) or _text(node.get("title"))) if t)[:DESCRIPTION_CHARS]


def _values(node: dict[str, Any], resolver: Resolver) -> list[str]:
    schema = resolver.resolve(node.get("schema")) if isinstance(node.get("schema"), dict) else node
    enum = schema.get("enum") if isinstance(schema, dict) else None
    if not isinstance(enum, list):
        items = resolver.resolve(schema.get("items")) if isinstance(schema, dict) else None
        enum = items.get("enum") if isinstance(items, dict) else None
    return [str(v) for v in enum[:12]] if isinstance(enum, list) else []


def _own_example(node: dict[str, Any], resolver: Resolver) -> bool:
    if any(k in node for k in EXAMPLE_KEYS):
        return True
    schema = resolver.resolve(node.get("schema")) if isinstance(node.get("schema"), dict) else None
    return isinstance(schema, dict) and any(k in schema for k in EXAMPLE_KEYS)


def _entry(kind: str, name: str, node: dict[str, Any], resolver: Resolver, owner: str, *, example: bool | None = None) -> Entry:
    description = _description(node) if kind != "parameter" else _text(node.get("description"))
    values = _values(node, resolver)
    words = tokens(f"{name} {description} {' '.join(values)}")
    return Entry(kind=kind, name=name, description=description, example=_own_example(node, resolver) if example is None else example,
                 values=values, owner=owner, words=frozenset(words), name_words=frozenset(tokens(name)))  # fmt: skip


class _FieldWalk:
    """Fields named as the scorer's ``_Fields`` names them, each kept once with its description."""

    def __init__(self, resolver: Resolver, entries: list[Entry]) -> None:
        self.resolver, self.entries = resolver, entries
        self.seen: set[str] = set()
        self.refs: set[str] = set()
        self.budget = MAX_NODES

    def reach(self, node: Any, owner: str, depth: int = 0) -> None:
        if not isinstance(node, dict) or depth > 12 or self.budget <= 0 or len(self.entries) >= MAX_ENTRIES:
            return
        self.budget -= 1
        ref = node.get("$ref")
        if isinstance(ref, str):
            if ref not in self.refs:
                self.refs.add(ref)
                self.reach(self.resolver.resolve(node), unquote(ref.rsplit("/", 1)[-1]), depth + 1)
            return
        props = node.get("properties")
        if isinstance(props, dict):
            for name, prop in props.items():
                if not isinstance(prop, dict):
                    continue
                key = f"{owner}.{name}"
                if not isinstance(prop.get("$ref"), str) and key not in self.seen:
                    self.seen.add(key)
                    self.entries.append(_entry("field", key, prop, self.resolver, owner))
                self.reach(prop, key, depth + 1)
        for sub, suffix in (("items", "[]"), ("additionalProperties", ".*")):
            self.reach(node.get(sub), owner + suffix, depth + 1)
        for combined in ("allOf", "oneOf", "anyOf"):
            for part in node.get(combined) if isinstance(node.get(combined), list) else []:
                self.reach(part, owner, depth + 1)


def _media(node: Any, resolver: Resolver, swagger2: bool) -> list[Any]:
    node = resolver.resolve(node)
    if not isinstance(node, dict):
        return []
    if swagger2:
        return [node["schema"]] if isinstance(node.get("schema"), dict) else []
    content = node.get("content")
    return [m["schema"] for m in content.values() if isinstance(m, dict) and isinstance(m.get("schema"), dict)] if isinstance(content, dict) else []


def index_spec(content: bytes | str) -> SpecIndex | None:
    """The spec's operations, parameters and fields, or None if it isn't an OpenAPI or Swagger spec."""
    doc = parse_spec(content)
    if doc is None:
        return None
    swagger2 = "swagger" in doc and "openapi" not in doc
    info = doc.get("info") if isinstance(doc.get("info"), dict) else {}
    resolver = Resolver(doc)
    entries: list[Entry] = []
    fields = _FieldWalk(resolver, entries)
    operations = 0
    for raw_path, item in doc["paths"].items():
        item = resolver.resolve(item)
        if not isinstance(item, dict):
            continue
        path_params = item.get("parameters") if isinstance(item.get("parameters"), list) else []
        for method in HTTP_METHODS:
            op = item.get(method)
            if not isinstance(op, dict) or len(entries) >= MAX_ENTRIES:
                continue
            operations += 1
            label = f"{method.upper()} {raw_path}"
            body = op.get("requestBody")
            responses = resolver.resolve(op.get("responses"))
            responses = responses if isinstance(responses, dict) else {}
            with_example = (body is not None and has_example(body, resolver)) or any(
                has_example(resolver.resolve(r), resolver) for code, r in responses.items() if str(code).startswith("2"))
            entries.append(_entry("operation", label, op, resolver, "", example=with_example))
            op_params = op.get("parameters") if isinstance(op.get("parameters"), list) else []
            params = [p for p in (resolver.resolve(p) for p in [*path_params, *op_params]) if isinstance(p, dict)]
            for p in params:
                if isinstance(p.get("name"), str) and p.get("in") != "body":
                    entries.append(_entry("parameter", f"{label} parameter {p['name']}", p, resolver, label))
            for p in params:
                if p.get("in") in ("body", "formData"):
                    for schema in _media(p, resolver, swagger2):
                        fields.reach(schema, f"{label} request")
            if body is not None:
                for schema in _media(body, resolver, False):
                    fields.reach(schema, f"{label} request")
            for code, resp in responses.items():
                for schema in _media(resp, resolver, swagger2):
                    fields.reach(schema, f"{label} {str(code).upper()}")
    version = f"Swagger {doc.get('swagger')}" if swagger2 else f"OpenAPI {doc.get('openapi')}"
    return SpecIndex(title=_text(info.get("title")), version=version, operations=operations, entries=entries)


def shown(entry: Entry, chars: int = 200) -> dict[str, Any]:
    """An entry as the model sees it in a tool result."""
    out: dict[str, Any] = {"kind": entry.kind, "name": entry.name}
    out["description"] = (entry.description[: chars - 1] + "…") if len(entry.description) > chars else entry.description
    if entry.values:
        out["values"] = entry.values
    out["example"] = entry.example
    return out
