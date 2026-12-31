"""Regenerate docs/MCP_TOOLS.md and docs/API_REFERENCE.md from the Tool Registry."""
import json, os, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("NOCTURNE_HOME", tempfile.mkdtemp())
from nocturne.config import Config  # noqa: E402
from nocturne.gateway.server import build  # noqa: E402
from nocturne import registry  # noqa: E402

build(Config(home=os.environ["NOCTURNE_HOME"], scaler_enabled=True))  # documented completely, also what is off by default
R = registry.REGISTRY
cats = {}
for s in R.values():
    cats.setdefault(s.category, []).append(s)
lines = ["# MCP_TOOLS — Nocturne operations\n", f"Total operations: **{len(R)}**, direct tools: **{sum(s.high_level for s in R.values())} + 3 discovery tools**. Off by default: **{len(cats['scaler'])} operations of Scaler** (`scaler_enabled` in `config/nocturne.json`).\n"]
for c in sorted(cats):
    lines.append(f"\n## {c}{' (off by default)' if c in registry.SWITCHES else ''}\n\n| Operation | Direct | Open Cubase | Summary |\n|---|---|---|---|")
    for s in sorted(cats[c], key=lambda x: x.name):
        lines.append(f"| `{s.name}` | {'✔' if s.high_level else ''} | {'changes' if s.mutates_cubase else ('reads' if s.needs_cubase else '')} | {s.summary} |")
(ROOT / "docs" / "MCP_TOOLS.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
api = ["# API_REFERENCE — JSON Schemas of all Nocturne operations\n"]
for n in sorted(R):
    api.append(f"\n## `{n}`\n\n{R[n].summary}\n\n```json\n{json.dumps(R[n].schema(), indent=1)}\n```")
(ROOT / "docs" / "API_REFERENCE.md").write_text("\n".join(api) + "\n", encoding="utf-8", newline="\n")
from nocturne.scaler import capabilities  # noqa: E402
(ROOT / "docs" / "SCALER_CAPABILITY_MATRIX.md").write_text("# Scaler Capability Matrix\n\nИзмерено: Scaler 3 v" + capabilities.MEASURED["version"] + ", отдельное приложение, Windows 11, " + capabilities.MEASURED["date"]
    + ".\nЧетвёртый столбец — плагин в Cubase 16 Pro, тот же день. `MANUAL` в нём значит «там ещё не проверено»: Nocturne сменит статус, когда подтвердит операцию чтением (`scaler_capabilities`).\n\n" + capabilities.markdown() + "\n", encoding="utf-8", newline="\n")
print("ok", len(R))
