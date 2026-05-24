import fitz
import cv2
import numpy as np
import re
import sys
from pathlib import Path

FIGURE_RE = re.compile(r"\bFig\.\s*(\d{1,2})\.(\d{1,3})(?:\(([A-Z])\)|([A-Z])\b)?", re.IGNORECASE)

def extract_diagrams_cv(pdf_path, output_dir):
    pdf_file = Path(pdf_path)
    if not pdf_file.exists():
        print(f"Error: Could not find {pdf_file}")
        sys.exit(1)
        
    doc = fitz.open(pdf_file)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    success_count = 0
    dpi = 200
    scale = dpi / 72.0
    
    print(f"Scanning {pdf_file.name} using Computer Vision extraction...")
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        
        # Get all text blocks
        blocks = page.get_text("dict")["blocks"]
        text_blocks = [b for b in blocks if b["type"] == 0]
        
        # Find all captions on this page
        captions = []
        for block in text_blocks:
            text = "".join(s["text"] for l in block["lines"] for s in l["spans"]).strip()
            match = FIGURE_RE.search(text)
            if match:
                figname = f"fig_{match.group(1).zfill(2)}_{match.group(2).zfill(3)}.png"
                captions.append((figname, fitz.Rect(block["bbox"])))
                
        if not captions:
            continue
            
        # We have captions! Let's process the page image
        pix = page.get_pixmap(dpi=dpi)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        
        if pix.n == 3:
            img_cv = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
        else:
            img_cv = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
            
        # Create a mask whiting out all text EXCEPT captions
        clean_img = img_cv.copy()
        caption_rects = [c[1] for c in captions]
        
        for block in text_blocks:
            rect = fitz.Rect(block["bbox"])
            # Don't white out if it's a caption
            is_caption = any(rect == c for c in caption_rects)
            if is_caption:
                continue
                
            x0 = max(0, int((rect.x0 - 5) * scale))
            y0 = max(0, int((rect.y0 - 5) * scale))
            x1 = min(clean_img.shape[1], int((rect.x1 + 5) * scale))
            y1 = min(clean_img.shape[0], int((rect.y1 + 5) * scale))
            cv2.rectangle(clean_img, (x0, y0), (x1, y1), (255, 255, 255), -1)
            
        gray = cv2.cvtColor(clean_img, cv2.COLOR_BGR2GRAY)
        _, thresh = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY_INV)
        
        # Dilate to group diagram parts together (but hopefully avoid headers/tables)
        kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (40, 40))
        dilated = cv2.dilate(thresh, kernel, iterations=1)
        
        contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        midpoint = int((page.rect.width / 2) * scale)
        
        for figname, cap_rect in captions:
            cap_y0 = int(cap_rect.y0 * scale)
            
            # Determine column of this specific caption
            is_left = cap_rect.x0 < page.rect.width / 2
            is_both = cap_rect.width > page.rect.width * 0.55 or (cap_rect.x0 < page.rect.width/2 - 40 and cap_rect.x1 > page.rect.width/2 + 40)
            
            # Find the contour closest to the caption
            best_contour = None
            min_dist = float('inf')
            
            for cnt in contours:
                x, y, w, h = cv2.boundingRect(cnt)
                if w < 30 or h < 30: # Ignore tiny noise
                    continue
                    
                # Check column overlap
                cnt_mid = x + w/2
                if not is_both:
                    if is_left and cnt_mid > midpoint: continue
                    if not is_left and cnt_mid < midpoint: continue
                    
                # Distance from bottom of contour to top of caption
                dist = cap_y0 - (y + h)
                
                # We want the contour that is directly above the caption
                if dist >= -30 and dist < min_dist:
                    min_dist = dist
                    best_contour = cnt
                    
            if best_contour is not None:
                x, y, w, h = cv2.boundingRect(best_contour)
                
                pad = 15
                crop_y0 = max(0, y - pad)
                crop_y1 = min(img_cv.shape[0], cap_y0 + int(cap_rect.height*scale) + pad)
                crop_x0 = max(0, x - pad)
                # Expand X to include caption if needed
                crop_x1 = max(x + w, int(cap_rect.x1 * scale))
                crop_x1 = min(img_cv.shape[1], crop_x1 + pad)
                
                final_crop = img_cv[crop_y0:crop_y1, crop_x0:crop_x1]
                
                # Check if it already exists to handle duplicates
                out_path = output_dir / figname
                dup_idx = 1
                while out_path.exists():
                    dup_idx += 1
                    name_parts = figname.split('.')
                    new_name = f"{name_parts[0]}_dup{dup_idx}.{name_parts[1]}"
                    out_path = output_dir / new_name
                    
                cv2.imwrite(str(out_path), final_crop)
                success_count += 1
            else:
                pass # print(f"Warning: Could not find diagram for {figname} on page {page_num + 1}")

    print(f"\nDone! Successfully extracted {success_count} diagrams using OpenCV to '{output_dir.name}'.")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Extract cropped diagrams using OpenCV")
    parser.add_argument("pdf", help="Path to the PDF file")
    parser.add_argument("--out", default="images_cv_final", help="Output directory")
    args = parser.parse_args()
    
    extract_diagrams_cv(args.pdf, args.out)
