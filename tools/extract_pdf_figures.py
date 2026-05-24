#!/usr/bin/env python
"""
Extract labeled figures from a PDF by rendering figure regions from the page.

This preserves labels that are printed as page text/vector content better than
extracting raw embedded images. Figures are named from the nearest caption:

    Fig. 18.18 -> fig_18_018.png
    duplicate/panel crops -> fig_18_018_a.png, fig_18_018_b.png

The tool also writes figure_index.csv with source page and caption metadata.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF
try:
    from PIL import Image, ImageDraw
except Exception:
    Image = None
    ImageDraw = None


FIGURE_RE = re.compile(
    r"\bFig\.\s*(\d{1,2})\.(\d{1,3})(?:\(([A-Z])\)|([A-Z])\b)?",
    re.IGNORECASE,
)


@dataclass
class Caption:
    chapter: int
    figure: int
    panel: str
    text: str
    bbox: fitz.Rect


@dataclass
class FigureCrop:
    chapter: int
    figure: int
    panel: str
    caption: str
    page_number: int
    crop: fitz.Rect


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Extract figure crops from a PDF into an images folder."
    )
    parser.add_argument("input_pdf", help="Path to input PDF")
    parser.add_argument(
        "output_dir",
        nargs="?",
        default="images",
        help="Folder to save PNG files. Default: images",
    )
    parser.add_argument(
        "--chapter",
        type=int,
        help="Only extract figures from this chapter number, e.g. --chapter 18",
    )
    parser.add_argument(
        "--pages",
        help="Optional PDF page selection, e.g. 1-3,8,10-12. Uses PDF page numbers starting at 1.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=220,
        help="Output image DPI. Default: 220",
    )
    parser.add_argument(
        "--margin",
        type=float,
        default=18,
        help="Extra crop margin in PDF points. Default: 18",
    )
    parser.add_argument(
        "--include-caption",
        action="store_true",
        help="Include the figure caption in the saved crop.",
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing PNG files.",
    )
    parser.add_argument(
        "--method",
        choices=["caption", "image", "graphics"],
        default="caption",
        help="Extraction method. caption crops around figure captions; image uses embedded image blocks only; graphics uses all large graphic clusters. Default: caption",
    )
    return parser.parse_args()


def parse_page_selection(selection: str | None, total_pages: int) -> list[int]:
    if not selection:
        return list(range(total_pages))

    pages: set[int] = set()
    for part in selection.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            start_text, end_text = part.split("-", 1)
            start = int(start_text)
            end = int(end_text)
            if start > end:
                raise ValueError(f"Invalid descending page range: {part}")
            pages.update(range(start, end + 1))
        else:
            pages.add(int(part))

    invalid = [page for page in pages if page < 1 or page > total_pages]
    if invalid:
        raise ValueError(f"Page selection out of range. PDF has {total_pages} pages; invalid: {invalid}")

    return [page - 1 for page in sorted(pages)]


def block_text(block: dict) -> str:
    if block.get("type") != 0:
        return ""
    return " ".join(
        span.get("text", "")
        for line in block.get("lines", [])
        for span in line.get("spans", [])
    ).strip()


def text_blocks(page: fitz.Page) -> list[dict]:
    blocks = [block for block in page.get_text("dict").get("blocks", []) if block.get("type") == 0]
    return sorted(blocks, key=lambda b: (b.get("bbox", [0, 0, 0, 0])[1], b.get("bbox", [0, 0, 0, 0])[0]))


def find_captions(page: fitz.Page, chapter_filter: int | None) -> list[Caption]:
    captions: list[Caption] = []
    blocks = text_blocks(page)

    for index, block in enumerate(blocks):
        text = block_text(block)
        if "Fig." not in text and "fig." not in text:
            continue

        for match in FIGURE_RE.finditer(text):
            before = text[max(0, match.start() - 35):match.start()].lower()
            after = text[match.end():match.end() + 80]
            previous_char = text[match.start() - 1] if match.start() > 0 else ""
            starts_caption = match.start() == 0
            has_caption_words = len(re.findall(r"[A-Za-z]{3,}", after)) >= 2
            embedded_caption = (
                previous_char != "("
                and not after.lstrip().startswith((")", ":", ";"))
                and has_caption_words
            )
            inline_reference = match.start() > 0 and not embedded_caption

            if "source" in before or inline_reference:
                continue

            chapter = int(match.group(1))
            figure = int(match.group(2))
            panel = (match.group(3) or match.group(4) or "").lower()
            if chapter_filter is not None and chapter != chapter_filter:
                continue

            caption_text = text[match.start():].strip() if embedded_caption and not starts_caption else text
            bbox = fitz.Rect(block["bbox"])

            # Captions often wrap to the next text block; include the next line if it
            # is close and does not begin a new paragraph heading.
            if index + 1 < len(blocks):
                next_block = blocks[index + 1]
                next_bbox = fitz.Rect(next_block["bbox"])
                next_text = block_text(next_block)
                if next_text and 0 <= next_bbox.y0 - bbox.y1 < 18 and len(next_text) < 220:
                    caption_text = f"{caption_text} {next_text}"
                    bbox |= next_bbox

            captions.append(Caption(chapter, figure, panel, caption_text, bbox))

    return captions


def image_bboxes(page: fitz.Page) -> list[fitz.Rect]:
    bboxes: list[fitz.Rect] = []
    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") == 1:
            rect = fitz.Rect(block["bbox"])
            if rect.width >= 40 and rect.height >= 40:
                bboxes.append(rect)
    return sorted(bboxes, key=lambda rect: (rect.y0, rect.x0))


def drawing_bboxes(page: fitz.Page) -> list[fitz.Rect]:
    bboxes: list[fitz.Rect] = []
    page_rect = page.rect
    for drawing in page.get_drawings():
        rect = fitz.Rect(drawing.get("rect"))
        if rect.is_empty:
            continue
        if rect.width < 8 and rect.height < 8:
            continue
        if rect.width > page_rect.width * 0.85 and rect.height > page_rect.height * 0.85:
            continue
        if rect.width > page_rect.width * 0.92:
            continue
        if rect.height > page_rect.height * 0.92:
            continue
        bboxes.append(rect)
    return sorted(bboxes, key=lambda rect: (rect.y0, rect.x0))


def is_page_banner(page_rect: fitz.Rect, rect: fitz.Rect) -> bool:
    return (
        rect.width >= page_rect.width * 0.88
        and rect.height <= page_rect.height * 0.14
    ) or (
        rect.height >= page_rect.height * 0.88
        and rect.width <= page_rect.width * 0.14
    )


def is_page_spanning_cluster(cluster: fitz.Rect, page_rect: fitz.Rect) -> bool:
    area_ratio = cluster.get_area() / page_rect.get_area()
    width_ratio = cluster.width / page_rect.width
    height_ratio = cluster.height / page_rect.height
    return (
        area_ratio >= 0.50
        or (width_ratio >= 0.85 and height_ratio >= 0.85)
        or (width_ratio >= 0.88 and height_ratio >= 0.12)
        or (height_ratio >= 0.88 and width_ratio >= 0.12)
    )


def graphic_candidates(page: fitz.Page) -> list[fitz.Rect]:
    page_rect = page.rect
    candidates = image_bboxes(page) + drawing_bboxes(page)
    filtered: list[fitz.Rect] = []
    for rect in candidates:
        if rect.width < 24 or rect.height < 24:
            continue
        if rect.width > page_rect.width * 0.9 and rect.height > page_rect.height * 0.9:
            continue
        if is_page_banner(page_rect, rect):
            continue
        filtered.append(rect)
    return sorted(filtered, key=lambda rect: (rect.y0, rect.x0))


def union_nearby_graphics(rects: list[fitz.Rect], pad: float = 48) -> list[fitz.Rect]:
    clusters: list[fitz.Rect] = []
    remaining = list(rects)
    while remaining:
        union = fitz.Rect(remaining.pop(0))
        changed = True
        while changed:
            changed = False
            next_remaining: list[fitz.Rect] = []
            expanded = fitz.Rect(union.x0 - pad, union.y0 - pad, union.x1 + pad, union.y1 + pad)
            for rect in remaining:
                if rect.intersects(expanded):
                    union |= rect
                    changed = True
                else:
                    next_remaining.append(rect)
            remaining = next_remaining
        clusters.append(union)
    return sorted(clusters, key=lambda rect: (rect.y0, rect.x0))


def column_rect(page: fitz.Page, caption: Caption) -> fitz.Rect:
    page_rect = page.rect
    margin = 36
    gutter_left = page_rect.width * 0.48
    gutter_right = page_rect.width * 0.52
    caption_center = (caption.bbox.x0 + caption.bbox.x1) / 2
    caption_width = caption.bbox.width

    if caption_width > page_rect.width * 0.55:
        return fitz.Rect(margin, page_rect.y0, page_rect.width - margin, page_rect.y1)
    if caption_center < page_rect.width / 2:
        return fitz.Rect(margin, page_rect.y0, gutter_left, page_rect.y1)
    return fitz.Rect(gutter_right, page_rect.y0, page_rect.width - margin, page_rect.y1)


def horizontal_overlap_ratio(a: fitz.Rect, b: fitz.Rect) -> float:
    overlap = max(0, min(a.x1, b.x1) - max(a.x0, b.x0))
    return overlap / max(1, min(a.width, b.width))


def same_column(a: fitz.Rect, b: fitz.Rect) -> bool:
    return horizontal_overlap_ratio(a, b) > 0.12


def previous_caption_boundary(captions: list[Caption], caption: Caption) -> float:
    boundary = 52.0
    for other in captions:
        if other is caption:
            continue
        if other.bbox.y1 < caption.bbox.y0 and same_column(other.bbox, caption.bbox):
            boundary = max(boundary, other.bbox.y1 + 8)
    return boundary


def next_caption_boundary(captions: list[Caption], caption: Caption, page_bottom: float) -> float:
    boundary = page_bottom
    for other in captions:
        if other is caption:
            continue
        if other.bbox.y0 > caption.bbox.y1 and same_column(other.bbox, caption.bbox):
            boundary = min(boundary, other.bbox.y0 - 8)
    return boundary


def nearby_graphics_for_caption(page: fitz.Page, captions: list[Caption], caption: Caption) -> fitz.Rect | None:
    page_rect = page.rect
    top = previous_caption_boundary(captions, caption)
    bottom = next_caption_boundary(captions, caption, page_rect.y1)
    band = fitz.Rect(page_rect.x0, top, page_rect.x1, bottom)

    graphics = image_bboxes(page) + drawing_bboxes(page)
    candidates: list[fitz.Rect] = []
    for rect in graphics:
        if rect.width < 6 or rect.height < 6:
            continue
        if not rect.intersects(band):
            continue
        # Avoid page rules and decorative running headers.
        if rect.height < 3 or rect.width < 3:
            continue
        candidates.append(rect)

    if not candidates:
        return None

    # Start with the graphic closest to the caption, then grow only through
    # locally adjacent graphics. This prevents a running-header image or other
    # remote decoration from stretching the crop into an almost full page.
    seed = min(candidates, key=lambda rect: min(abs(rect.y1 - caption.bbox.y0), abs(rect.y0 - caption.bbox.y1)))

    union = fitz.Rect(seed)
    remaining = [rect for rect in candidates if rect != seed]
    changed = True
    while changed:
        changed = False
        next_remaining: list[fitz.Rect] = []
        expanded = fitz.Rect(union.x0 - 45, union.y0 - 45, union.x1 + 45, union.y1 + 45)
        for rect in remaining:
            if rect.intersects(expanded):
                union |= rect
                changed = True
            else:
                next_remaining.append(rect)
        remaining = next_remaining

    # Some figures are composed of widely separated panels. Include any remaining
    # larger graphic candidates from the same caption band so the full figure crop
    # is preserved instead of returning only the nearest cluster.
    for rect in remaining:
        if rect.width >= 40 and rect.height >= 40:
            union |= rect

    return union


def is_label_candidate(text: str) -> bool:
    if not text:
        return False
    if "Fig." in text or "fig." in text:
        return False
    if len(text) > 180:
        return False
    letters = [char for char in text if char.isalpha()]
    if letters and sum(1 for char in letters if char.isupper()) / len(letters) > 0.85:
        return False
    paragraph_words = {
        "the",
        "these",
        "this",
        "that",
        "therefore",
        "however",
        "because",
        "which",
        "whereas",
    }
    first_word = text.split()[0].strip(".,:;").lower() if text.split() else ""
    if first_word in paragraph_words and len(text.split()) > 5:
        return False
    return True


def include_nearby_label_text(page: fitz.Page, image_union: fitz.Rect, caption: Caption | None = None) -> fitz.Rect:
    label_search = fitz.Rect(image_union)
    label_search.x0 -= 250
    label_search.x1 += 250
    label_search.y0 -= 120
    label_search.y1 += 120

    page_rect = page.rect
    label_search.x0 = max(page_rect.x0, label_search.x0)
    label_search.x1 = min(page_rect.x1, label_search.x1)
    label_search.y0 = max(page_rect.y0, label_search.y0)
    label_search.y1 = min(page_rect.y1, label_search.y1)

    crop = fitz.Rect(image_union)
    for block in text_blocks(page):
        text = block_text(block)
        if not is_label_candidate(text):
            continue
        rect = fitz.Rect(block["bbox"])
        if rect.height > 60 or (rect.width > 200 and len(text) > 80):
            continue
        if caption is not None and rect.intersects(caption.bbox):
            continue
        if rect.intersects(label_search):
            crop |= rect
    return crop


def shrink_crop_to_graphics_and_caption(page: fitz.Page, crop_rect: fitz.Rect, caption: Caption | None = None) -> fitz.Rect:
    """Try to reduce a wide crop area to the actual graphic regions + caption.

    This trims away large paragraph text columns when a fallback full-width
    band was used. If no graphic blocks intersect the crop, the original
    rect is returned unchanged.
    """
    graphics = [r for r in (image_bboxes(page) + drawing_bboxes(page)) if r.intersects(crop_rect)]
    if not graphics:
        return crop_rect

    union = fitz.Rect(graphics[0])
    for r in graphics[1:]:
        union |= r

    # Ensure caption remains included when requested
    if caption is not None:
        union |= caption.bbox

    # Add a small safety padding so labels just outside graphics are preserved
    pad = 12
    union = fitz.Rect(union.x0 - pad, union.y0 - pad, union.x1 + pad, union.y1 + pad)
    page_rect = page.rect
    union.x0 = max(page_rect.x0, union.x0)
    union.y0 = max(page_rect.y0, union.y0)
    union.x1 = min(page_rect.x1, union.x1)
    union.y1 = min(page_rect.y1, union.y1)
    return union


def keep_nearby_label_text_only(page: fitz.Page, crop_rect: fitz.Rect, caption: Caption | None = None) -> fitz.Rect:
    """Return a rect that is the union of detected graphics + caption +
    only those text label blocks that lie close to the graphics.

    This prevents distant headings or paragraph text from being included as
    'labels' when a wide band crop is used as a fallback.
    """
    union_graph = fitz.Rect(crop_rect)

    pad = 40
    expanded = fitz.Rect(union_graph.x0 - pad, union_graph.y0 - pad, union_graph.x1 + pad, union_graph.y1 + pad)

    label_rects: list[fitz.Rect] = []
    for block in text_blocks(page):
        text = block_text(block)
        if not is_label_candidate(text):
            continue
        rect = fitz.Rect(block['bbox'])
        if rect.height > 60 or (rect.width > 200 and len(text) > 80):
            continue
        if caption is not None and rect.intersects(caption.bbox):
            continue
        if rect.intersects(expanded):
            label_rects.append(rect)

    final = fitz.Rect(union_graph)
    if caption is not None:
        final |= caption.bbox
    for r in label_rects:
        final |= r

    # small safety padding
    pad2 = 12
    final = fitz.Rect(final.x0 - pad2, final.y0 - pad2, final.x1 + pad2, final.y1 + pad2)
    page_rect = page.rect
    final.x0 = max(page_rect.x0, final.x0)
    final.y0 = max(page_rect.y0, final.y0)
    final.x1 = min(page_rect.x1, final.x1)
    final.y1 = min(page_rect.y1, final.y1)
    return final


def nearest_caption_for_image(image: fitz.Rect, captions: list[Caption]) -> Caption | None:
    if not captions:
        return None

    def score(caption: Caption) -> tuple[int, float]:
        cap = caption.bbox
        horizontal_overlap = max(0, min(image.x1, cap.x1) - max(image.x0, cap.x0))
        overlaps_column = horizontal_overlap > min(image.width, cap.width) * 0.15

        if cap.y0 >= image.y1 - 8:
            vertical_distance = cap.y0 - image.y1
            direction_score = 0
        elif cap.y1 <= image.y0 + 8:
            vertical_distance = image.y0 - cap.y1
            direction_score = 1
        else:
            vertical_distance = 0
            direction_score = 2

        column_penalty = 0 if overlaps_column else 600
        return (direction_score, vertical_distance + column_penalty)

    return min(captions, key=score)


def expand_crop(page: fitz.Page, image: fitz.Rect, caption: Caption | None, margin: float, include_caption: bool) -> fitz.Rect:
    crop = fitz.Rect(image)
    if include_caption and caption is not None:
        crop |= caption.bbox

    crop.x0 -= margin
    crop.y0 -= margin
    crop.x1 += margin
    crop.y1 += margin

    page_rect = page.rect
    crop.x0 = max(page_rect.x0, crop.x0)
    crop.y0 = max(page_rect.y0, crop.y0)
    crop.x1 = min(page_rect.x1, crop.x1)
    crop.y1 = min(page_rect.y1, crop.y1)
    return crop


def discover_figure_crops(
    document: fitz.Document,
    selected_pages: list[int],
    chapter_filter: int | None,
    margin: float,
    include_caption: bool,
) -> list[FigureCrop]:
    grouped: dict[tuple[int, int, int, str, str], tuple[Caption, fitz.Rect]] = {}

    for page_index in selected_pages:
        page = document[page_index]
        captions = find_captions(page, chapter_filter)
        images = image_bboxes(page)
        if not captions or not images:
            continue

        for image in images:
            caption = nearest_caption_for_image(image, captions)
            if not caption:
                continue
            key = (page_index + 1, caption.chapter, caption.figure, caption.panel, caption.text)
            if key in grouped:
                existing_caption, existing_rect = grouped[key]
                grouped[key] = (existing_caption, existing_rect | image)
            else:
                grouped[key] = (caption, fitz.Rect(image))

    crops: list[FigureCrop] = []
    for (page_number, _chapter, _figure, _panel, _caption_text), (caption, image_union) in grouped.items():
        page = document[page_number - 1]
        image_union = include_nearby_label_text(page, image_union, caption)
        crop = expand_crop(page, image_union, caption, margin, include_caption)
        crops.append(
            FigureCrop(
                chapter=caption.chapter,
                figure=caption.figure,
                panel=caption.panel,
                caption=caption.text,
                page_number=page_number,
                crop=crop,
            )
        )

    return sorted(crops, key=lambda item: (item.page_number, item.chapter, item.figure, item.panel))


def discover_graphic_crops(
    document: fitz.Document,
    selected_pages: list[int],
    chapter_filter: int | None,
    margin: float,
    include_caption: bool,
) -> list[FigureCrop]:
    grouped: dict[tuple[int, int, int, str, str], tuple[Caption | None, fitz.Rect]] = {}

    for page_index in selected_pages:
        page = document[page_index]
        captions = find_captions(page, chapter_filter)
        graphics = graphic_candidates(page)
        if not graphics:
            continue

        clusters = [
            rect
            for rect in union_nearby_graphics(graphics, pad=48)
            if rect.width >= 70
            and rect.height >= 70
            and not is_page_spanning_cluster(rect, page.rect)
        ]
        for index, cluster in enumerate(clusters, start=1):
            caption = nearest_caption_for_image(cluster, captions) if captions else None
            if caption:
                key = (page_index + 1, caption.chapter, caption.figure, caption.panel, caption.text)
            else:
                key = (page_index + 1, 0, index, "", "")

            if key in grouped:
                existing_caption, existing_rect = grouped[key]
                grouped[key] = (existing_caption, existing_rect | cluster)
            else:
                grouped[key] = (caption, fitz.Rect(cluster))

    crops: list[FigureCrop] = []
    for (page_number, chapter, figure, panel, caption_text), (caption, image_union) in grouped.items():
        page = document[page_number - 1]
        if is_page_spanning_cluster(image_union, page.rect):
            continue
        image_union = include_nearby_label_text(page, image_union, caption) if caption is not None else image_union
        crop = expand_crop(page, image_union, caption, margin, include_caption)
        crops.append(
            FigureCrop(
                chapter=chapter,
                figure=figure,
                panel=panel,
                caption=caption.text if caption is not None else caption_text,
                page_number=page_number,
                crop=crop,
            )
        )

    return sorted(crops, key=lambda item: (item.page_number, item.chapter, item.figure, item.panel))


def discover_figure_crops_by_caption(
    document: fitz.Document,
    selected_pages: list[int],
    chapter_filter: int | None,
    margin: float,
    include_caption: bool,
) -> list[FigureCrop]:
    crops: list[FigureCrop] = []

    for page_index in selected_pages:
        page = document[page_index]
        captions = find_captions(page, chapter_filter)
        for caption in captions:
            graphics_union = nearby_graphics_for_caption(page, captions, caption)
            top_floor = max(previous_caption_boundary(captions, caption), caption.bbox.y0 - 550)

            is_fallback = False
            if graphics_union is None:
                is_fallback = True
                page_rect = page.rect
                top = previous_caption_boundary(captions, caption)
                
                # Hybrid Fallback: Confine it strictly to the column width
                midpoint = page_rect.width / 2
                is_left = caption.bbox.x0 < midpoint
                is_both = caption.bbox.width > page_rect.width * 0.55 or (caption.bbox.x0 < midpoint - 40 and caption.bbox.x1 > midpoint + 40)
                
                if is_both:
                    col_x0, col_x1 = page_rect.x0, page_rect.x1
                elif is_left:
                    col_x0, col_x1 = page_rect.x0, midpoint
                else:
                    col_x0, col_x1 = midpoint, page_rect.x1
                    
                # The fallback box is just the column above the caption
                graphics_union = fitz.Rect(col_x0, top, col_x1, caption.bbox.y0)

            if is_fallback:
                # Keep only nearby label text, ignore massive distant text
                graphics_union = keep_nearby_label_text_only(page, graphics_union, caption)
                # Apply a floor limit so we don't go to the top of the page endlessly
                graphics_union.y0 = max(graphics_union.y0, top_floor)
            else:
                graphics_union = keep_nearby_label_text_only(page, graphics_union, caption)
                
            crop = expand_crop(page, graphics_union, caption, margin, include_caption)
            crops.append(
                FigureCrop(
                    chapter=caption.chapter,
                    figure=caption.figure,
                    panel=caption.panel,
                    caption=caption.text,
                    page_number=page_index + 1,
                    crop=crop,
                )
            )

    return sorted(crops, key=lambda item: (item.page_number, item.chapter, item.figure, item.panel))


def base_filename(crop: FigureCrop) -> str:
    suffix = f"_{crop.panel}" if crop.panel else ""
    if crop.chapter > 0:
        return f"fig_{crop.chapter:02d}_{crop.figure:03d}{suffix}"
    return f"fig_p{crop.page_number:03d}_{crop.figure:02d}{suffix}"


def write_crops(
    document: fitz.Document,
    crops: list[FigureCrop],
    output_dir: Path,
    dpi: int,
    overwrite: bool,
) -> list[dict[str, str | int]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    rows: list[dict[str, str | int]] = []

    for crop in crops:
        base = base_filename(crop)
        duplicate_index = counts.get(base, 0)
        counts[base] = duplicate_index + 1

        if duplicate_index == 0 and (overwrite or not Path(output_dir, f"{base}.png").exists()):
            filename = f"{base}.png"
        else:
            filename = f"{base}_dup{duplicate_index + 1}.png"

        output_path = output_dir / filename
        if output_path.exists() and not overwrite:
            raise FileExistsError(f"Output exists. Use --overwrite: {output_path}")

        page = document[crop.page_number - 1]
        
        # We must output an image for every index. If the crop is a full page, 
        # we will aggressively shrink-wrap it using Pillow instead of skipping it.
        page_rect = page.rect
        
        is_full_page = crop.crop.height > page_rect.height * 0.75
        
        pixmap = page.get_pixmap(clip=crop.crop, dpi=dpi, alpha=False)

        if Image is not None:
            try:
                img = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                draw = ImageDraw.Draw(img)
                scale = dpi / 72.0

                for block in text_blocks(page):
                    tb = block_text(block)
                    if not tb:
                        continue
                    if 'Fig.' in tb or 'fig.' in tb:
                        continue
                    if is_label_candidate(tb):
                        continue
                    rect = fitz.Rect(block['bbox'])
                    if not rect.intersects(crop.crop):
                        continue
                    left = int((rect.x0 - crop.crop.x0) * scale)
                    top = int((rect.y0 - crop.crop.y0) * scale)
                    right = int((rect.x1 - crop.crop.x0) * scale)
                    bottom = int((rect.y1 - crop.crop.y0) * scale)
                    left = max(0, left)
                    top = max(0, top)
                    right = min(pixmap.width, right)
                    bottom = min(pixmap.height, bottom)
                    if right > left and bottom > top:
                        draw.rectangle([left, top, right, bottom], fill=(255, 255, 255))
                        
                if is_full_page:
                    # Auto-crop the remaining content to shrink it down from full-page size
                    from PIL import ImageChops
                    bg = Image.new(img.mode, img.size, (255, 255, 255))
                    diff = ImageChops.difference(img, bg)
                    diff = ImageChops.add(diff, diff, 2.0, -100)
                    bbox = diff.getbbox()
                    if bbox:
                        img = img.crop(bbox)

                img.save(output_path)
            except Exception:
                pixmap.save(output_path)
        else:
            pixmap.save(output_path)

        figure_value = f"{crop.chapter}.{crop.figure}" if crop.chapter > 0 else f"page.{crop.page_number}.{crop.figure}"
        rows.append(
            {
                "file": filename,
                "page": crop.page_number,
                "figure": figure_value,
                "caption": crop.caption,
            }
        )

    return rows


def write_index(output_dir: Path, rows: list[dict[str, str | int]]) -> None:
    index_path = output_dir / "figure_index.csv"
    with index_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "page", "figure", "caption"])
        writer.writeheader()
        writer.writerows(rows)


def main() -> int:
    args = parse_args()
    try:
        pdf_path = Path(args.input_pdf).expanduser().resolve()
        output_dir = Path(args.output_dir).expanduser().resolve()
        if not pdf_path.exists():
            raise FileNotFoundError(f"Input PDF not found: {pdf_path}")

        document = fitz.open(pdf_path)
        selected_pages = parse_page_selection(args.pages, document.page_count)
        if args.method == "caption":
            crops = discover_figure_crops_by_caption(
                document=document,
                selected_pages=selected_pages,
                chapter_filter=args.chapter,
                margin=args.margin,
                include_caption=args.include_caption,
            )
        elif args.method == "image":
            crops = discover_figure_crops(
                document=document,
                selected_pages=selected_pages,
                chapter_filter=args.chapter,
                margin=args.margin,
                include_caption=args.include_caption,
            )
        else:
            crops = discover_graphic_crops(
                document=document,
                selected_pages=selected_pages,
                chapter_filter=args.chapter,
                margin=args.margin,
                include_caption=args.include_caption,
            )
        rows = write_crops(document, crops, output_dir, args.dpi, args.overwrite)
        write_index(output_dir, rows)
        document.close()

        print(f"Extracted {len(rows)} figure crop(s) to: {output_dir}")
        print(f"Index: {output_dir / 'figure_index.csv'}")
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
