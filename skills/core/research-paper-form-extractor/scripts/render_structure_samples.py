#!/usr/bin/env python3
"""Render selected source-PDF pages and build compact visual-audit contact sheets."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def font(size: int):
    try:
        return ImageFont.truetype("arial.ttf", size)
    except OSError:
        return ImageFont.load_default()


def fit_image(image: Image.Image, width: int, height: int) -> Image.Image:
    copy = image.copy()
    copy.thumbnail((width, height), Image.Resampling.LANCZOS)
    return copy


def render_paper(json_path: Path, output_dir: Path, pdftoppm: Path, dpi: int) -> Path | None:
    record = json.loads(json_path.read_text(encoding="utf-8"))
    if record.get("source_type") != "pdf_full_text":
        return None
    pdf = Path(record["source_file"])
    pages = record.get("selected_visual_pages", [])[:6]
    if not pages:
        return None
    paper_dir = output_dir / record["paper_id"]
    paper_dir.mkdir(parents=True, exist_ok=True)
    rendered = []
    for page in pages:
        prefix = paper_dir / f"page_{page:03d}"
        subprocess.run([
            str(pdftoppm), "-f", str(page), "-l", str(page), "-r", str(dpi),
            "-png", "-singlefile", str(pdf), str(prefix)
        ], check=True, capture_output=True)
        path = prefix.with_suffix(".png")
        rendered.append((page, path))

    cell_w, cell_h, header_h, margin = 680, 900, 90, 24
    rows = (len(rendered) + 1) // 2
    canvas = Image.new("RGB", (2 * cell_w + 3 * margin, header_h + rows * cell_h + (rows + 1) * margin), "white")
    draw = ImageDraw.Draw(canvas)
    draw.text((margin, 18), f"{record['paper_id']} — {record['title'][:115]}", fill="#102a43", font=font(24))
    for idx, (page, path) in enumerate(rendered):
        row, col = divmod(idx, 2)
        x = margin + col * (cell_w + margin)
        y = header_h + margin + row * cell_h
        image = fit_image(Image.open(path).convert("RGB"), cell_w, cell_h - 40)
        px = x + (cell_w - image.width) // 2
        canvas.paste(image, (px, y + 34))
        draw.rectangle((x, y, x + cell_w, y + cell_h), outline="#9fb3c8", width=2)
        draw.text((x + 10, y + 4), f"Source page {page}", fill="#334e68", font=font(20))
    out = output_dir / f"{record['paper_id']}_VISUAL_AUDIT_CONTACT_SHEET.png"
    canvas.save(out, dpi=(150, 150), optimize=True)
    return out


def build_atlases(contact_sheets: list[Path], output_dir: Path) -> None:
    atlas_dir = output_dir / "CORPUS_ATLASES"
    atlas_dir.mkdir(exist_ok=True)
    per_atlas = 4
    for batch_index in range(0, len(contact_sheets), per_atlas):
        batch = contact_sheets[batch_index:batch_index + per_atlas]
        thumbs = []
        for path in batch:
            image = Image.open(path).convert("RGB")
            image.thumbnail((1200, 1450), Image.Resampling.LANCZOS)
            thumbs.append((path.stem.split("_")[0], image.copy()))
        w, h, margin, header = 2500, 3200, 40, 90
        canvas = Image.new("RGB", (w, h), "white")
        draw = ImageDraw.Draw(canvas)
        draw.text((margin, 20), f"Corpus visual audit atlas {batch_index // per_atlas + 1}", fill="#102a43", font=font(34))
        for idx, (label, image) in enumerate(thumbs):
            row, col = divmod(idx, 2)
            x = margin + col * 1210
            y = header + margin + row * 1510
            canvas.paste(image, (x, y + 36))
            draw.text((x, y), label, fill="#334e68", font=font(26))
        canvas.save(atlas_dir / f"CORPUS_VISUAL_AUDIT_ATLAS_{batch_index // per_atlas + 1:02d}.jpg", quality=88, optimize=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--papers-json-dir", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--pdftoppm", required=True, type=Path)
    parser.add_argument("--dpi", type=int, default=100)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    contacts = []
    for json_path in sorted(args.papers_json_dir.glob("*.json")):
        out = render_paper(json_path, args.output_dir, args.pdftoppm, args.dpi)
        if out:
            contacts.append(out)
    build_atlases(contacts, args.output_dir)
    print(json.dumps({"contact_sheets": len(contacts), "atlases": (len(contacts) + 3) // 4}))


if __name__ == "__main__":
    main()
