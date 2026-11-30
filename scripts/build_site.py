"""Build the static, in-browser version of the app (Gradio-Lite) into ./site.

app.py runs in the visitor's browser on Pyodide, so the result can sit on any static host (GitHub Pages
here). There is no server and no API key: it always runs in offline mode, with the same tools, gates and
audit log.

Gradio-Lite 5.45 no longer installs on its own: its gradio_client wheel accepts any huggingface-hub, so
micropip picks today's 2.x and then gradio's own "<1.0" pin fails. The build therefore ships a copy of
Gradio-Lite whose web worker first installs scripts/lite-pins.txt, the pure-Python dependencies resolved
as of the Gradio-Lite release date (uv pip compile --exclude-newer 2025-09-10, minus what Pyodide ships).

    python scripts/build_site.py && python -m http.server -d site 8000
"""

from __future__ import annotations

import base64
import hashlib
import html
import io
import json
import re
import shutil
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "site"
CACHE = ROOT / ".cache"
LITE_VERSION = "5.45.0"
LITE_TARBALL = f"https://registry.npmjs.org/@gradio/lite/-/lite-{LITE_VERSION}.tgz"
LITE_SHA512 = "7ZkKvXxrHPa6c633WQjD4KM6IlDos9a+IFwLBhfoq7PTb3tKWarYcVr5OAEsOkzDob7hJiz2RoeubhQG9YCUDA=="
PINS = ROOT / "scripts" / "lite-pins.txt"
PYODIDE_PACKAGES = ["pandas", "pyyaml", "lxml", "pillow"]  # compiled packages that ship with Pyodide
SOURCES = ["app.py", "agent/**/*.py", "ui/*.py", "ui/styles.css", "config/rates.yaml", "data/*.csv", "assets/logo.svg"]
STATIC = ["assets/fonts/*.woff2", "assets/fonts/*.ttf", "assets/logo.svg"]  # fetched by the page, not by Python

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>paypilot</title>
<meta name="description" content="A payroll agent that catches mistakes before the money goes out. Runs in your browser.">
<link rel="icon" href="assets/logo.svg" type="image/svg+xml">
<script type="module" crossorigin src="lite/lite.js"></script>
<link rel="stylesheet" href="lite/lite.css">
<style>
  html, body {{ margin: 0; background: #F4F4F2; }}
  @media (prefers-color-scheme: dark) {{ html, body {{ background: #111111; }} }}
</style>
</head>
<body>
<gradio-lite>
<gradio-requirements>
{requirements}
</gradio-requirements>
{files}
</gradio-lite>
<script>
  // The Lite worker resolves file URLs from its own folder, so make them absolute first.
  for (const f of document.querySelectorAll("gradio-file[url]")) f.setAttribute("url", new URL(f.getAttribute("url"), document.baseURI).href);
</script>
</body>
</html>
"""


def _expand(patterns: list[str]) -> list[Path]:
    return sorted({p for pattern in patterns for p in ROOT.glob(pattern) if "__pycache__" not in p.parts})


def _lite_tarball() -> bytes:
    CACHE.mkdir(exist_ok=True)
    cached = CACHE / f"gradio-lite-{LITE_VERSION}.tgz"
    if not cached.exists():
        with urllib.request.urlopen(LITE_TARBALL, timeout=120) as resp:
            cached.write_bytes(resp.read())
    data = cached.read_bytes()
    if base64.b64encode(hashlib.sha512(data).digest()).decode() != LITE_SHA512:
        cached.unlink()
        raise SystemExit("gradio-lite tarball does not match the pinned sha512")
    return data


def _install_lite(dest: Path) -> None:
    """Unpack Gradio-Lite's dist/ (no source maps) and make its worker install our pins before gradio."""
    with tarfile.open(fileobj=io.BytesIO(_lite_tarball()), mode="r:gz") as tar:
        for member in tar.getmembers():
            if not member.isfile() or not member.name.startswith("package/dist/") or member.name.endswith(".map"):
                continue
            target = dest / member.name.removeprefix("package/dist/")
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(tar.extractfile(member).read())
    pins = [line.strip() for line in PINS.read_text().splitlines() if line.strip() and not line.startswith("#")]
    hook = re.compile(r'await (\w+)\.add_mock_package\("ffmpy","0\.3\.0"\),')
    workers = [p for p in (dest / "assets").glob("webworker-*.js") if hook.search(p.read_text())]
    if len(workers) != 1:
        raise SystemExit(f"expected one Gradio-Lite worker to patch, found {len(workers)}")
    code = workers[0].read_text()
    code = hook.sub(lambda m: m.group(0) + f"await {m.group(1)}.install.callKwargs({json.dumps(pins)},{{keep_going:!0}}),",
                    code, count=1)
    workers[0].write_text(code)


def build() -> Path:
    if OUT.exists():
        shutil.rmtree(OUT)
    sources, static = _expand(SOURCES), _expand(STATIC)
    for path in {*sources, *static}:
        target = OUT / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
    _install_lite(OUT / "lite")
    tags = []
    for path in sources:
        rel = html.escape(path.relative_to(ROOT).as_posix())
        entry = " entrypoint" if rel == "app.py" else ""
        tags.append(f'<gradio-file name="{rel}" url="{rel}"{entry}></gradio-file>')
    (OUT / "index.html").write_text(PAGE.format(requirements="\n".join(PYODIDE_PACKAGES), files="\n".join(tags)), encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    return OUT


if __name__ == "__main__":
    out = build()
    files = [p for p in out.rglob("*") if p.is_file()]
    print(f"built {out}: {len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.1f} MB")
