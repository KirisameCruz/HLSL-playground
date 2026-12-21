from __future__ import annotations

import re
from pathlib import Path
from export_gizmo_asset import build_gizmo_bundle


ROOT = Path(__file__).resolve().parent.parent
HTML_PATH = ROOT / "hlsl-playground.html"
BUNDLE_PATH = Path(__file__).resolve().parent / "out" / "hajimi_gizmo_bundle.json"

START_MARK = "/*__HAJIMI_GIZMO_BUNDLE_START__*/"
END_MARK = "/*__HAJIMI_GIZMO_BUNDLE_END__*/"


def inject() -> None:
    if not BUNDLE_PATH.exists():
        build_gizmo_bundle()
    bundle_text = BUNDLE_PATH.read_text(encoding="utf-8").strip()
    html = HTML_PATH.read_text(encoding="utf-8")
    pattern = re.compile(re.escape(START_MARK) + r"[\s\S]*?" + re.escape(END_MARK))
    if not pattern.search(html):
        raise RuntimeError(f"Could not find gizmo bundle markers in {HTML_PATH}")
    new_html = pattern.sub(lambda _: START_MARK + bundle_text + END_MARK, html, count=1)
    HTML_PATH.write_text(new_html, encoding="utf-8", newline="\n")
    print(f"Injected {len(bundle_text)} bytes gizmo bundle into {HTML_PATH} (total {len(new_html)} bytes)")


if __name__ == "__main__":
    build_gizmo_bundle()
    inject()
