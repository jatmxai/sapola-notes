#!/usr/bin/env python3
import argparse
import csv
import re
import sys
from pathlib import Path
import fitz  # PyMuPDF
import cv2
import numpy as np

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

def determine_column(bbox: fitz.Rect, page_width: float) -> str:
    midpoint = page_width / 2.0
    width = bbox.width
    
    if width > page_width * 0.55:
        return "both"
    
    caption_center = (bbox.x0 + bbox.x1) / 2.0
    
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
        if rect.y1 <= top_y0 + 5:
            horizontal_overlap = max(0, min(rect.x1, x_max) - max(rect.x0, x_min))
            if horizontal_overlap > min(rect.width, x_max - x_min) * 0.5:
                valid_blocks.append(block)
                
    if not valid_blocks:
        return ""
        
    closest_block = max(valid_blocks, key=lambda b: fitz.Rect(b["bbox"]).y1)
    
    lines = closest_block.get("lines", [])
    if not lines:
        return ""
        
    last_lines = lines[-2:]
    text = " ".join(
        span.get("text", "")
        for line in last_lines
        for span in line.get("spans", [])
    ).strip()
    
    return text

def find_image_top_cv(page: fitz.Page, caption_bbox: fitz.Rect, column_bounds: tuple[float, float], text_blocks_list: list[dict]) -> float:
    # We want to search upwards from the caption.
    # First, find the text block immediately above this caption in the same column
    # to serve as a ceiling (we shouldn't search past previous text).
    
    x_min, x_max = column_bounds
    ceiling_y = 0.0
    
    # Sort blocks from bottom to top
    sorted_blocks = sorted(text_blocks_list, key=lambda b: fitz.Rect(b["bbox"]).y1, reverse=True)
    for block in sorted_blocks:
        rect = fitz.Rect(block["bbox"])
        # If it's above the caption
        if rect.y1 < caption_bbox.y0 - 5:
            # If it overlaps horizontally
            horizontal_overlap = max(0, min(rect.x1, x_max) - max(rect.x0, x_min))
            if horizontal_overlap > min(rect.width, x_max - x_min) * 0.5:
                ceiling_y = rect.y1
                break
                
    # Define the search area
    search_rect = fitz.Rect(x_min, ceiling_y, x_max, caption_bbox.y0)
    
    # If search area is too small, just return the caption top
    if search_rect.height < 10:
        return caption_bbox.y0
        
    # Render the search area to an image
    # We use a higher DPI for better OpenCV accuracy, e.g., 150
    dpi = 150
    scale = dpi / 72.0
    pix = page.get_pixmap(clip=search_rect, dpi=dpi, alpha=False)
    
    # Convert PyMuPDF pixmap to OpenCV image (numpy array)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n == 3: # RGB
        gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    else:
        gray = img
        
    # Threshold the image. Assuming black graphics on white background.
    # Pixels less than 240 (not white) are considered content.
    _, thresh = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY_INV)
    
    # Find all non-zero pixels (content)
    coords = cv2.findNonZero(thresh)
    
    if coords is None:
        # No graphics found, return caption top
        return caption_bbox.y0
        
    # Find the minimum y coordinate of the content
    # Coordinates in OpenCV are (x, y) from top-left of the image
    min_y = np.min(coords[:, 0, 1])
    
    # Convert back to PDF coordinates
    pdf_top_y = search_rect.y0 + (min_y / scale)
    
    # Add a small padding
    pdf_top_y = max(ceiling_y, pdf_top_y - 5)
    
    return pdf_top_y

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
                
            dist_bottom = round(page_height - bbox.y1, 2)
            
            # Use OpenCV to find the top of the image
            top_y0 = find_image_top_cv(page, bbox, (col_x_min, col_x_max), blocks)
            
            image_top_dist_bottom = round(page_height - top_y0, 2)
            preceding = get_preceding_text(blocks, top_y0, (col_x_min, col_x_max))
            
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
        
    print(f"Successfully processed {len(rows)} figures using OpenCV.")
    print(f"Results written to {output_csv}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf_path")
    parser.add_argument("output_csv")
    args = parser.parse_args()
    
    process_pdf(Path(args.pdf_path), Path(args.output_csv))
