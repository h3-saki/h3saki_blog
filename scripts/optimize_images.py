#!/usr/bin/env python3
"""压缩封面图与内容图（Hugo 构建前执行）。

等价于 GitHub Actions 工作流中的 ImageMagick/pngquant 管线，供没有这些
二进制工具的构建环境使用（如 Cloudflare Workers Builds 镜像）：

- 封面图（static/img）：JPEG 最长缩到 1400px 宽、质量 72；
  PNG 量化为 256 色调色板（对应 pngquant --quality=65-80）。
- 内容图（其余目录）：JPEG 重编码质量 85；PNG 无损最大压缩
  （对应 mogrify -quality 90）。

依赖：pip install pillow
"""

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
COVER_DIR = ROOT / "static" / "img"
SKIP_DIRS = {".git", ".github", "archetypes", "layouts", "node_modules",
             "public", "_site", "vendor", "scripts", "themes"}

COVER_MAX_WIDTH = 1400
COVER_JPEG_QUALITY = 72
CONTENT_JPEG_QUALITY = 85

JPEG_MODES = ("RGB", "L")
PNG_QUANT_MODES = ("RGB", "RGBA", "L", "LA", "P")


def save_jpeg(img: Image.Image, path: Path, quality: int) -> None:
    kwargs = {"quality": quality, "optimize": True, "progressive": True}
    icc = img.info.get("icc_profile")
    if icc:
        kwargs["icc_profile"] = icc
    img.save(path, "JPEG", **kwargs)


def compress_cover_jpeg(path: Path) -> None:
    img = Image.open(path)
    if img.width > COVER_MAX_WIDTH:
        # mogrify -resize "1400x>"：只缩小不放大
        ratio = COVER_MAX_WIDTH / img.width
        img = img.resize((COVER_MAX_WIDTH, round(img.height * ratio)), Image.LANCZOS)
    if img.mode not in JPEG_MODES:
        img = img.convert("RGB")
    save_jpeg(img, path, COVER_JPEG_QUALITY)


def compress_cover_png(path: Path) -> None:
    img = Image.open(path)
    if img.mode not in PNG_QUANT_MODES:
        img = img.convert("RGB")
    # RGBA/P 只能用 FASTOCTREE；RGB/L 用效果更好的 MEDIANCUT
    method = (Image.Quantize.FASTOCTREE if img.mode in ("RGBA", "P", "LA", "PA")
              else Image.Quantize.MEDIANCUT)
    img.quantize(colors=256, method=method,
                 dither=Image.Dither.FLOYDSTEINBERG).save(path, "PNG", optimize=True)


def compress_content_jpeg(path: Path) -> None:
    img = Image.open(path)
    if img.mode not in JPEG_MODES:
        img = img.convert("RGB")
    save_jpeg(img, path, CONTENT_JPEG_QUALITY)


def compress_content_png(path: Path) -> None:
    # PNG 的 -quality 90 在 ImageMagick 里等于无损最大压缩级别，保持无损
    Image.open(path).save(path, "PNG", optimize=True, compress_level=9)


def main() -> int:
    cover_jpegs = [p for p in COVER_DIR.rglob("*")
                   if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg")]
    cover_pngs = [p for p in COVER_DIR.rglob("*")
                  if p.is_file() and p.suffix.lower() == ".png"]
    content = [p for d in sorted(ROOT.iterdir())
               if d.is_dir() and d.name not in SKIP_DIRS
               for p in d.rglob("*")
               if p.is_file() and p.suffix.lower() in (".jpg", ".jpeg", ".png")]

    for path in cover_jpegs:
        compress_cover_jpeg(path)
    for path in cover_pngs:
        compress_cover_png(path)
    for path in content:
        if path.suffix.lower() == ".png":
            compress_content_png(path)
        else:
            compress_content_jpeg(path)

    print(f"optimized {len(cover_jpegs)} cover JPEGs, {len(cover_pngs)} cover PNGs, "
          f"{len(content)} content images")
    return 0


if __name__ == "__main__":
    sys.exit(main())
