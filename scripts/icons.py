# /// script
# requires-python = ">=3.10"
# dependencies = ["resvg-py==0.5.0", "pillow==12.0.0"]
# ///
"""アイコンの PNG を SVG の原本から書き出し、測り、プレビューを作る。

  uv run scripts/icons.py export                 icons/src/*.svg から icons/ と docs/assets/ を書き出す
  uv run scripts/icons.py measure                icons/icon{16,32,48,128}.png の外枠・色数・四隅のアルファを出す
  uv run scripts/icons.py preview OUT.png [NAME=SMALL.svg:LARGE.svg ...]
                                                 白と #202124 に重ねた実寸と8倍のプレビューを作る。
                                                 NAME を省くと icons/src の原本を使う

16 と 32 は icon-small.svg（16×16 の画素に合わせた版）、48 と 128 は icon-large.svg（128 の版、
周りに 16px の透明な余白）から書き出す。
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import resvg_py
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "icons" / "src"
SMALL = SRC / "icon-small.svg"
LARGE = SRC / "icon-large.svg"
SIZES = {16: SMALL, 32: SMALL, 48: LARGE, 128: LARGE}
DOCS_ASSETS = (32, 128)  # docs/assets に同じものを置くサイズ
BACKGROUNDS = {"white": (255, 255, 255, 255), "dark": (32, 33, 36, 255)}  # #202124
# コントラスト比だけを測る背景。chrome-dark は Chrome 159 のダークのツールバーを撮った画素の色
CONTRAST_BGS = {**{k: v[:3] for k, v in BACKGROUNDS.items()}, "chrome-dark": (54, 56, 63)}


def render(svg: Path, size: int) -> Image.Image:
    png = resvg_py.svg_to_bytes(svg_path=str(svg), width=size, height=size)
    im = Image.open(io.BytesIO(bytes(png))).convert("RGBA")
    if im.size != (size, size):
        raise SystemExit(f"{svg} を {size}px で描くと {im.size} になった")
    return im


def export() -> None:
    for svg in (SMALL, LARGE):
        if not svg.is_file():
            raise SystemExit(f"原本が無い: {svg}")
    for size, svg in SIZES.items():
        im = render(svg, size)
        out = ROOT / "icons" / f"icon{size}.png"
        im.save(out, optimize=True)
        print(f"{out.relative_to(ROOT)} <- {svg.relative_to(ROOT)}")
        if size in DOCS_ASSETS:
            doc = ROOT / "docs" / "assets" / f"icon{size}.png"
            im.save(doc, optimize=True)
            print(f"{doc.relative_to(ROOT)} <- {svg.relative_to(ROOT)}")


def measure() -> None:
    print("size  bbox(不透明の外枠 x0,y0,x1,y1)  余白(左,上,右,下)  色数(RGBA全体/不透明のみ)  四隅のアルファ")
    for size in SIZES:
        im = Image.open(ROOT / "icons" / f"icon{size}.png").convert("RGBA")
        if im.size != (size, size):
            raise SystemExit(f"icon{size}.png の大きさが {im.size}")
        bbox = im.getchannel("A").getbbox()
        x0, y0, x1, y1 = bbox
        pad = (x0, y0, size - x1, size - y1)
        px = list(im.getdata())
        all_colors = len(set(px))
        opaque = len({p for p in px if p[3] == 255})
        corners = [im.getpixel(xy)[3] for xy in ((0, 0), (size - 1, 0), (0, size - 1), (size - 1, size - 1))]
        print(f"{size:>4}  {str(bbox):<30}  {str(pad):<16}  {all_colors:>3} / {opaque:<3}                {corners}")
    # 輪郭の色（外枠の上辺の中央の画素）と、白・#202124 とのコントラスト比
    im = Image.open(ROOT / "icons" / "icon16.png").convert("RGBA")
    x0, y0, x1, _ = im.getchannel("A").getbbox()
    edge = im.getpixel(((x0 + x1) // 2, y0))[:3]
    for name, bg in CONTRAST_BGS.items():
        print(f"輪郭 #{'%02x%02x%02x' % edge} と {name} #{'%02x%02x%02x' % bg} のコントラスト比: {contrast(edge, bg):.2f}")


def luminance(rgb: tuple[int, int, int]) -> float:
    def ch(c: int) -> float:
        c = c / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    r, g, b = (ch(c) for c in rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def preview(out: Path, sets: list[tuple[str, Path, Path]]) -> None:
    scale = 8
    gap = 12
    label_h = 16
    # 各案: 1行に 白・暗 の2面。各面に 16実寸, 32実寸, 48実寸, 128実寸, 16を8倍, 32を4倍(=16ptのRetina相当を拡大)
    cell_w = 16 + 32 + 48 + 128 + 16 * scale + 32 * 4 + gap * 7
    cell_h = max(128, 16 * scale) + gap * 2
    W = cell_w * 2
    H = (cell_h + label_h) * len(sets)
    canvas = Image.new("RGBA", (W, H), (200, 200, 200, 255))
    draw = ImageDraw.Draw(canvas)
    for row, (name, small, large) in enumerate(sets):
        imgs = {16: render(small, 16), 32: render(small, 32), 48: render(large, 48), 128: render(large, 128)}
        y = row * (cell_h + label_h)
        draw.text((4, y + 2), name, fill=(0, 0, 0, 255))
        for col, (bgname, bg) in enumerate(BACKGROUNDS.items()):
            x = col * cell_w
            panel = Image.new("RGBA", (cell_w, cell_h), bg)
            px = gap
            for s in (16, 32, 48, 128):
                panel.alpha_composite(imgs[s], (px, gap))
                px += s + gap
            panel.alpha_composite(imgs[16].resize((16 * scale, 16 * scale), Image.NEAREST), (px, gap))
            px += 16 * scale + gap
            panel.alpha_composite(imgs[32].resize((32 * 4, 32 * 4), Image.NEAREST), (px, gap))
            canvas.alpha_composite(panel, (x, y + label_h))
    out.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out)
    print(out)


def main(argv: list[str]) -> None:
    if not argv:
        raise SystemExit(__doc__)
    cmd, rest = argv[0], argv[1:]
    if cmd == "export":
        export()
    elif cmd == "measure":
        measure()
    elif cmd == "preview":
        if not rest:
            raise SystemExit("preview には出力先の PNG を渡す")
        out = Path(rest[0])
        sets = []
        for spec in rest[1:]:
            name, paths = spec.split("=", 1)
            small, large = paths.split(":", 1)
            sets.append((name, Path(small), Path(large)))
        if not sets:
            sets = [("current", SMALL, LARGE)]
        preview(out, sets)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
