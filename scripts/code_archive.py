"""python code_archive.py <new zip>: the program files of Nocturne (no settings, no workspace, no .venv)."""
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARTS = ("src", "scripts", "setup", "docs", "tools", "tests", "pyproject.toml", "requirements.txt")


def main(dst: str) -> int:
    out = Path(dst)
    out.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with zipfile.ZipFile(out, "x", zipfile.ZIP_DEFLATED) as z:
        for part in PARTS:
            p = ROOT / part
            for f in ([p] if p.is_file() else sorted(p.rglob("*"))):
                if f.is_file() and "__pycache__" not in f.parts and not any(x.endswith(".egg-info") for x in f.parts):
                    z.write(f, f.relative_to(ROOT).as_posix())
                    n += 1
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None and "src/nocturne/__init__.py" in z.namelist()
    print(f"  {n} files -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1]))