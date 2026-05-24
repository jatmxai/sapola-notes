import fitz
from PIL import Image, ImageDraw, ImageChops
from pathlib import Path
import re
import sys

FIGURE_RE = re.compile(r"\bFig\.\s*(\d{1,2})\.(\d{1,3})", re.IGNORECASE)

def extract_with_masking(pdf_path, output_dir):
    pdf_file = Path(pdf_path)
    if not pdf_file.exists():
        print(f"Error: Could not find {pdf_file}")
        sys.exit(1)
        
    doc = fitz.open(pdf_file)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    dpi = 220
    scale = dpi / 72.0
    success_count = 0
    
    print(f"Scanning {pdf_file.name} using image masking...")
    
    for page_num in range(len(doc)):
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
            
        page_width = page.rect.width
        midpoint = page_width / 2
        
        for figname, cap_rect in captions:
            # Fix invalid characters in figname
            figname = figname.replace('\n', '').replace(' ', '_').replace('\r', '')
            
            # 1. Determine the column area
            is_both = cap_rect.width > page_width * 0.55 or (cap_rect.x0 < midpoint - 40 and cap_rect.x1 > midpoint + 40)
            is_left = cap_rect.x0 < midpoint
            
            if is_both:
                col_x0, col_x1 = 0, page_width
            elif is_left:
                col_x0, col_x1 = 0, midpoint
            else:
                col_x0, col_x1 = midpoint, page_width
                
            # 2. Grab the entire column from the top of the page down to the caption
            crop_rect = fitz.Rect(col_x0, 0, col_x1, cap_rect.y0)
            
            # Extract this strip
            pix = page.get_pixmap(clip=crop_rect, dpi=dpi, alpha=False)
            img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            draw = ImageDraw.Draw(img)
            
            # 3. White out paragraphs and headers
            for block in text_blocks:
                rect = fitz.Rect(block["bbox"])
                
                if not rect.intersects(crop_rect):
                    continue
                    
                text = "".join(s["text"] for l in block["lines"] for s in l["spans"]).strip()
                
                is_paragraph = False
                if len(text) > 80: is_paragraph = True
                if rect.width > (col_x1 - col_x0) * 0.8: is_paragraph = True
                
                words = text.split()
                if len(words) > 5 and text.endswith('.'): is_paragraph = True
                if rect.y1 < page.rect.height * 0.08: is_paragraph = True # Headers
                
                if is_paragraph or "Table" in text[:15]:
                    left = int((rect.x0 - crop_rect.x0) * scale)
                    top = int((rect.y0 - crop_rect.y0) * scale)
                    right = int((rect.x1 - crop_rect.x0) * scale)
                    bottom = int((rect.y1 - crop_rect.y0) * scale)
                    
                    pad = int(4 * scale)
                    draw.rectangle([left-pad, top-pad, right+pad, bottom+pad], fill=(255, 255, 255))
            
            # 4. Crop out empty white space at the top using ImageChops
            bg = Image.new(img.mode, img.size, (255, 255, 255))
            diff = ImageChops.difference(img, bg)
            diff = ImageChops.add(diff, diff, 2.0, -100)
            bbox = diff.getbbox()
            
            if bbox:
                final_img = img.crop(bbox)
                
                out_path = output_dir / figname
                dup_idx = 1
                while out_path.exists():
                    dup_idx += 1
                    name_parts = figname.split('.')
                    new_name = f"{name_parts[0]}_dup{dup_idx}.{name_parts[1]}"
                    out_path = output_dir / new_name
                    
                final_img.save(str(out_path))
                success_count += 1

    print(f"\nDone! Extracted {success_count} diagrams to '{output_dir.name}'.")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", help="Path to PDF")
    parser.add_argument("--out", default="images_masking_final", help="Output directory")
    args = parser.parse_args()
    
    extract_with_masking(args.pdf, args.out)
