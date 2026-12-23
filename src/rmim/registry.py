"""Tool Registry: every RMIM operation is registered once with category, flags and a JSON schema derived
from its signature. The MCP gateway exposes high-level operations as tools and everything else through
`rmim_call` + `rmim_search_capabilities` (keeps the client's context small)."""
from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import TypeAdapter, create_model


@dataclass
class OpSpec:
    name: str
    category: str
    func: Callable
    summary: str
    high_level: bool = False
    mutates_reaper: bool = False
    needs_reaper: bool = False
    aliases: list[str] = field(default_factory=list)

    def schema(self) -> dict:
        import typing
        sig = inspect.signature(self.func)
        hints = typing.get_type_hints(getattr(self.func, "__func__", self.func))
        fields = {}
        for pname, p in sig.parameters.items():
            if pname == "self":
                continue
            ann = hints.get(pname, Any)
            default = p.default if p.default is not inspect._empty else ...
            fields[pname] = (ann, default)
        M = create_model(f"{self.name}_args", **fields)
        s = M.model_json_schema()
        s.pop("title", None)
        return s

    def describe(self) -> dict:
        return {"name": self.name, "category": self.category, "summary": self.summary, "high_level": self.high_level,
                "needs_reaper": self.needs_reaper, "mutates_reaper": self.mutates_reaper, "input_schema": self.schema()}


REGISTRY: dict[str, OpSpec] = {}


def op(category: str, summary: str, *, high_level: bool = False, mutates_reaper: bool = False, needs_reaper: bool = False,
       name: str | None = None, aliases: list[str] | None = None):
    def deco(f):
        n = name or f.__name__
        f._rmim_op = OpSpec(n, category, f, summary, high_level, mutates_reaper, needs_reaper or mutates_reaper, aliases or [])
        return f
    return deco


def collect(service) -> dict[str, OpSpec]:
    REGISTRY.clear()
    for attr in dir(service):
        fn = getattr(service, attr)
        spec = getattr(fn, "_rmim_op", None)
        if spec is None:
            continue
        bound = OpSpec(spec.name, spec.category, fn, spec.summary, spec.high_level, spec.mutates_reaper, spec.needs_reaper, spec.aliases)
        REGISTRY[spec.name] = bound
        for a in spec.aliases:
            REGISTRY[a] = OpSpec(a, spec.category, fn, f"alias of {spec.name}: {spec.summary}", False, spec.mutates_reaper, spec.needs_reaper)
    return REGISTRY


def call(name: str, args: dict | None = None) -> Any:
    if name not in REGISTRY:
        raise KeyError(f"unknown operation '{name}'. Use rmim_search_capabilities.")
    spec = REGISTRY[name]
    from pydantic import validate_call
    return validate_call(spec.func)(**(args or {}))


def search(query: str = "", category: str | None = None, limit: int = 40) -> list[dict]:
    q = query.lower().split()
    out = []
    for s in REGISTRY.values():
        if category and s.category != category:
            continue
        hay = f"{s.name} {s.category} {s.summary}".lower()
        score = sum(hay.count(w) for w in q) if q else 1
        if score:
            out.append((score, s))
    out.sort(key=lambda x: (-x[0], x[1].name))
    return [{"name": s.name, "category": s.category, "summary": s.summary, "needs_reaper": s.needs_reaper, "high_level": s.high_level}
            for _, s in out[:limit]]
