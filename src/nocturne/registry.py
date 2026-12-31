"""Tool Registry: every Nocturne operation is registered once with category, flags and a JSON schema derived
from its signature. The MCP gateway exposes high-level operations as tools and everything else through
`nocturne_call` + `nocturne_search_capabilities` (keeps the client's context small)."""
from __future__ import annotations

import inspect
from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import create_model


@dataclass
class OpSpec:
    name: str
    category: str
    func: Callable
    summary: str
    high_level: bool = False
    mutates_cubase: bool = False
    needs_cubase: bool = False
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
                "needs_cubase": self.needs_cubase, "mutates_cubase": self.mutates_cubase, "input_schema": self.schema()}


REGISTRY: dict[str, OpSpec] = {}
OFF: dict[str, str] = {}  # operations that exist but are switched off in the configuration -> how to switch them on
SWITCHES = {"scaler": "scaler_enabled"}  # category -> key in config/nocturne.json; without such a key in the service's configuration the category is on


def op(category: str, summary: str, *, high_level: bool = False, mutates_cubase: bool = False, needs_cubase: bool = False,
       name: str | None = None, aliases: list[str] | None = None):
    def deco(f):
        n = name or f.__name__
        f._nocturne_op = OpSpec(n, category, f, summary, high_level, mutates_cubase, needs_cubase or mutates_cubase, aliases or [])
        return f
    return deco


def collect(service) -> dict[str, OpSpec]:
    REGISTRY.clear()
    OFF.clear()
    cfg = getattr(service, "cfg", None)
    for attr in dir(service):
        fn = getattr(service, attr)
        spec = getattr(fn, "_nocturne_op", None)
        if spec is None:
            continue
        key = SWITCHES.get(spec.category)
        if key and not getattr(cfg, key, True):
            OFF.update({n: f"switched off: set \"{key}\": true in config/nocturne.json and restart the MCP client" for n in (spec.name, *spec.aliases)})
            continue
        bound = OpSpec(spec.name, spec.category, fn, spec.summary, spec.high_level, spec.mutates_cubase, spec.needs_cubase, spec.aliases)
        REGISTRY[spec.name] = bound
        for a in spec.aliases:
            REGISTRY[a] = OpSpec(a, spec.category, fn, f"alias of {spec.name}: {spec.summary}", False, spec.mutates_cubase, spec.needs_cubase)
    return REGISTRY


def get(name: str) -> OpSpec:
    if name in OFF:
        raise KeyError(f"operation '{name}' is {OFF[name]}")
    if name not in REGISTRY:
        raise KeyError(f"unknown operation '{name}'. Use nocturne_search_capabilities.")
    return REGISTRY[name]


def call(name: str, args: dict | None = None) -> Any:
    spec = get(name)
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
    return [{"name": s.name, "category": s.category, "summary": s.summary, "needs_cubase": s.needs_cubase, "high_level": s.high_level}
            for _, s in out[:limit]]
