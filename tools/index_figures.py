#!/usr/bin/env python3
import argparse
import csv
import re
import sys
from pathlib import Path
import fitz  # PyMuPDF

FIGURE_RE = re.compile(
    r"\bFig\.\s*(\d{1,2})\.(\d{1,3})(?:\(([A-Z])\)|([A-Z])\b)?",
    re.IGNORECASE,
)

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

def find_captions(page: fitz.Page) -> list[dict]:
    captions = []
    blocks = text_blocks(page)
    
    for index, block in enumerate(blocks):
        text = block_text(block)
        if "Fig." not in text and "fig." not in text:
            continue
            
        for match in FIGURE_RE.finditer(text):
            chapter = int(match.group(1))
            figure = int(match.group(2))
            panel = (match.group(3) or match.group(4) or "").lower()
            
            # Very basic check to avoid inline references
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

            caption_text = text[match.start():].strip() if embedded_caption and not starts_caption else text
            bbox = fitz.Rect(block["bbox"])
            
            # Combine with next line if caption wraps
            if index + 1 < len(blocks):
                next_block = blocks[index + 1]
                next_bbox = fitz.Rect(next_block["bbox"])
                next_text = block_text(next_block)
                if next_text and 0 <= next_bbox.y0 - bbox.y1 < 18 and len(next_text) < 220:
                    caption_text = f"{caption_text} {next_text}"
                    bbox |= next_bbox
            
            figname = f"Fig. {chapter}.{figure}{panel}"
            captions.append({
                "figname": figname,
                "text": caption_text,
                "bbox": bbox
            })
            
    return captions

def get_graphics(page: fitz.Page) -> list[fitz.Rect]:
    bboxes = []
    page_rect = page.rect
    
    # Image blocks
    for block in page.get_text("dict").get("blocks", []):
        if block.get("type") == 1:
            rect = fitz.Rect(block["bbox"])
            if rect.width >= 40 and rect.height >= 40:
                bboxes.append(rect)
                
    # Vector drawings
    for drawing in page.get_drawings():
        rect = fitz.Rect(drawing.get("rect"))
        if rect.is_empty or (rect.width < 8 and rect.height < 8):
            continue
        # Avoid full page borders
        if rect.width > page_rect.width * 0.92 or rect.height > page_rect.height * 0.92:
            continue
        bboxes.append(rect)
        
    return bboxes

def determine_column(bbox: fitz.Rect, page_width: float) -> str:
    midpoint = page_width / 2.0
    width = bbox.width
    
    # If the caption spans significantly across the middle
    if width > page_width * 0.55:
        return "both"
    
    caption_center = (bbox.x0 + bbox.x1) / 2.0
    
    # If it's relatively wide and crosses the midpoint
    if bbox.x0 < midpoint - 40 and bbox.x1 > midpoint + 40:
        return "both"
        
    if caption_center < midpoint:
        return "left"
    return "right"

def get_preceding_text(blocks: list[dict], top_y0: float, column_bounds: tuple[float, float]) -> str:
    x_min, x_max = column_bounds
    
    valid_blocks = []
    for block in blocks:
        rect = fitz.Rect(block["bbox"])
        # Block must be above the image top_y0
        if rect.y1 <= top_y0 + 5:  # small margin
            # Check if block overlaps horizontally with the column
            horizontal_overlap = max(0, min(rect.x1, x_max) - max(rect.x0, x_min))
            if horizontal_overlap > min(rect.width, x_max - x_min) * 0.5:
                valid_blocks.append(block)
                
    if not valid_blocks:
        return ""
        
    # Get the block closest to top_y0 (highest y1)
    closest_block = max(valid_blocks, key=lambda b: fitz.Rect(b["bbox"]).y1)
    
    lines = closest_block.get("lines", [])
    if not lines:
        return ""
        
    # Take the last 2 lines
    last_lines = lines[-2:]
    text = " ".join(
        span.get("text", "")
        for line in last_lines
        for span in line.get("spans", [])
    ).strip()
    
    return text

def process_pdf(pdf_path: Path, output_csv: Path):
    doc = fitz.open(pdf_path)
    rows = []
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        page_rect = page.rect
        page_height = page_rect.height
        page_width = page_rect.width
        midpoint = page_width / 2.0
        
        captions = find_captions(page)
        if not captions:
            continue
            
        graphics = get_graphics(page)
        blocks = text_blocks(page)
        
        for cap in captions:
            bbox = cap["bbox"]
            column = determine_column(bbox, page_width)
            
            # Define horizontal bounds for the column
            if column == "both":
                col_x_min, col_x_max = page_rect.x0, page_rect.x1
            elif column == "left":
                col_x_min, col_x_max = page_rect.x0, midpoint + 40
            else:
                col_x_min, col_x_max = midpoint - 40, page_rect.x1
                
            # Distance from bottom
            dist_bottom = round(page_height - bbox.y1, 2)
            
            # Find top boundary of the image
            # Look for graphics above the caption in the same column
            graphics_above = []
            for g in graphics:
                if g.y1 <= bbox.y1 + 10: # Graphics above or slightly overlapping the caption bottom
                    # Check column intersection
                    overlap = max(0, min(g.x1, col_x_max) - max(g.x0, col_x_min))
                    if overlap > 10:
                        graphics_above.append(g)
            
            # We want graphics that are part of this figure cluster. 
            # Walk upwards from caption
            current_y0 = bbox.y0
            found_graphics = False
            
            # Sort bottom-to-top
            graphics_above.sort(key=lambda r: r.y1, reverse=True)
            
            for g in graphics_above:
                # If the graphic is reasonably close to our current top boundary
                if g.y1 >= current_y0 - 80:
                    current_y0 = min(current_y0, g.y0)
                    found_graphics = True
                else:
                    break # gap is too large, probably previous figure or header
                    
            top_y0 = current_y0 if found_graphics else bbox.y0
            image_top_dist_bottom = round(page_height - top_y0, 2)
            
            # Get preceding text
            preceding = get_preceding_text(blocks, top_y0, (col_x_min, col_x_max)) if found_graphics else ""
            
            rows.append({
                "figname": cap["figname"],
                "page_no": page_num + 1,
                "column": column,
                "caption_distance_from_bottom": dist_bottom,
                "image_top_distance_from_bottom": image_top_dist_bottom,
                "preceding_text": preceding
            })
            
    doc.close()
    
    with output_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "figname", 
            "page_no", 
            "column", 
            "caption_distance_from_bottom", 
            "image_top_distance_from_bottom", 
            "preceding_text"
        ])
        writer.writeheader()
        writer.writerows(rows)
        
    print(f"Successfully processed {len(rows)} figures.")
    print(f"Results written to {output_csv}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf_path")
    parser.add_argument("output_csv")
    args = parser.parse_args()
    
    process_pdf(Path(args.pdf_path), Path(args.output_csv))
