# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["playwright==1.49.1", "pillow==12.0.0"]
# ///
"""プロモーション タイル（小、440×280）を store/tile/tile.html から撮る。

  uv run scripts/tiles.py            store/ja-tile-440x280.png と store/en-tile-440x280.png を書き出す

アイコンは icons/icon128.png を 116px で置く。CWS はアルファなしの PNG を求めるので RGB で保存する。
1.0.0 のタイルを作った HTML（2026-11-10 の会話に残っていたもの）を、そのまま store/tile/ に置いた。
"""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
HTML = ROOT / "store" / "tile" / "tile.html"


def main() -> None:
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")  # 入っている Google Chrome を使い、Playwright のブラウザを落とさない
        for lang in ("ja", "en"):
            pg = b.new_page(viewport={"width": 440, "height": 280})
            pg.goto(HTML.as_uri() + "#" + lang)
            pg.wait_for_function("document.images[0].complete && document.images[0].naturalWidth > 0")
            pg.wait_for_timeout(300)
            im = Image.open(io.BytesIO(pg.screenshot())).convert("RGB")
            if im.size != (440, 280):
                raise SystemExit(f"{lang}: {im.size}")
            out = ROOT / "store" / f"{lang}-tile-440x280.png"
            im.save(out, optimize=True)
            print(f"{out.relative_to(ROOT)} {im.size} {im.mode}")
            pg.close()
        b.close()


if __name__ == "__main__":
    main()
