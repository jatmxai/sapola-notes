import fitz
from PIL import Image, ImageDraw
from pathlib import Path
import re
import sys

FIGURE_RE = re.compile(r"\bFig\.\s*(\d{1,2})\.(\d{1,3})", re.IGNORECASE)

def extract_with_masking(pdf_path, output_dir):
    doc = fitz.open(pdf_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    dpi = 220
    scale = dpi / 72.0
    
    # We will test on just 5 pages to debug
    for page_num in range(25, 30):
        page = doc[page_num]
        blocks = page.get_text("dict")["blocks"]
        text_blocks = [b for b in blocks if b["type"] == 0]
        
        captions = []
        for block in text_blocks:
            text = "".join(s["text"] for l in block["lines"] for s in l["spans"]).strip()
            match = FIGURE_RE.search(text)
            if match:
                figname = f"fig_{match.group(1).zfill(2)}_{match.group(2).zfill(3)}.png"
                captions.append((figname, fitz.Rect(block["bbox"])))
                
        if not captions:
            continue
            
        print(f"Page {page_num+1} Captions:", [c[0] for c in captions])
        
        # Determine crop region based on captions
        page_width = page.rect.width
        midpoint = page_width / 2
        
        for figname, cap_rect in captions:
            # 1. Determine the column area
            is_both = cap_rect.width > page_width * 0.55 or (cap_rect.x0 < midpoint - 40 and cap_rect.x1 > midpoint + 40)
            is_left = cap_rect.x0 < midpoint
            
            if is_both:
                col_x0, col_x1 = 0, page_width
            elif is_left:
                col_x0, col_x1 = 0, midpoint
            else:
                col_x0, col_x1 = midpoint, page_width
                
            # 2. To avoid bad OCR bounds, we will grab the entire column from the top of the page down to the caption!
            # We will rely on Python PIL to literally "white out" the text blocks, leaving only the drawing!
            crop_rect = fitz.Rect(col_x0, 0, col_x1, cap_rect.y0)
            
            # Extract this massive strip
            pix = page.get_pixmap(clip=crop_rect, dpi=dpi, alpha=False)
            
            # Convert to PIL Image
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            draw = ImageDraw.Draw(img)
            
            # Now, go through all text blocks and white out anything that is NOT a small label
            for block in text_blocks:
                rect = fitz.Rect(block["bbox"])
                
                # Only care about blocks inside our crop
                if not rect.intersects(crop_rect):
                    continue
                    
                text = "".join(s["text"] for l in block["lines"] for s in l["spans"]).strip()
                
                # Heuristic: Is it a paragraph?
                is_paragraph = False
                if len(text) > 80: is_paragraph = True
                if rect.width > (col_x1 - col_x0) * 0.8: is_paragraph = True
                
                words = text.split()
                if len(words) > 5 and text.endswith('.'): is_paragraph = True
                
                # If it's a paragraph or header, white it out!
                if is_paragraph or "Table" in text[:15]:
                    # Map pdf coordinates to image coordinates
                    left = int((rect.x0 - crop_rect.x0) * scale)
                    top = int((rect.y0 - crop_rect.y0) * scale)
                    right = int((rect.x1 - crop_rect.x0) * scale)
                    bottom = int((rect.y1 - crop_rect.y0) * scale)
                    
                    # Add padding
                    pad = int(4 * scale)
                    draw.rectangle([left-pad, top-pad, right+pad, bottom+pad], fill=(255, 255, 255))
            
            # Finally, we have an image with only the diagram and small labels!
            # We must now crop out the empty white space at the top
            from PIL import ImageChops
            bg = Image.new(img.mode, img.size, img.getpixel((0,0)))
            diff = ImageChops.difference(img, bg)
            diff = ImageChops.add(diff, diff, 2.0, -100)
            bbox = diff.getbbox()
            
            if bbox:
                final_img = img.crop(bbox)
                final_img.save(output_dir / f"test_mask_{figname}")
                print(f"Extracted test_mask_{figname}")

if __name__ == "__main__":
    extract_with_masking("Vishram Singh Textbook of Anatomy Vol 1.pdf", "test_masking")
