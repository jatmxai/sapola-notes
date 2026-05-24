import fitz
import cv2
import numpy as np

def extract_figure_cv(pdf_path, page_num):
    doc = fitz.open(pdf_path)
    page = doc[page_num - 1] # Page 26 is index 25
    
    dpi = 200
    scale = dpi / 72.0
    pix = page.get_pixmap(dpi=dpi)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    
    if pix.n == 3:
        img_cv = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    else:
        img_cv = cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        
    blocks = page.get_text("dict")["blocks"]
    text_blocks = [b for b in blocks if b["type"] == 0]
    
    # We find all captions on the page
    caption_rect = None
    for block in text_blocks:
        text = "".join(s["text"] for l in block["lines"] for s in l["spans"]).strip()
        if "Fig." in text:
            caption_rect = fitz.Rect(block["bbox"])
            break
            
    if not caption_rect:
        print("Caption not found on page", page_num)
        return
        
    print(f"Caption found at {caption_rect}")
    
    # Create mask whiting out text
    clean_img = img_cv.copy()
    for block in text_blocks:
        rect = fitz.Rect(block["bbox"])
        if rect == caption_rect:
            continue
        x0 = max(0, int((rect.x0 - 5) * scale))
        y0 = max(0, int((rect.y0 - 5) * scale))
        x1 = min(clean_img.shape[1], int((rect.x1 + 5) * scale))
        y1 = min(clean_img.shape[0], int((rect.y1 + 5) * scale))
        cv2.rectangle(clean_img, (x0, y0), (x1, y1), (255, 255, 255), -1)
        
    gray = cv2.cvtColor(clean_img, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(gray, 240, 255, cv2.THRESH_BINARY_INV)
    
    # Mask out everything below caption and in wrong column
    midpoint = int((page.rect.width / 2) * scale)
    cap_y0 = int(caption_rect.y0 * scale)
    
    if caption_rect.x0 < page.rect.width / 2:
        # Left column
        cv2.rectangle(thresh, (midpoint, 0), (thresh.shape[1], thresh.shape[0]), 0, -1)
    else:
        # Right column
        cv2.rectangle(thresh, (0, 0), (midpoint, thresh.shape[0]), 0, -1)
        
    cv2.rectangle(thresh, (0, cap_y0), (thresh.shape[1], thresh.shape[0]), 0, -1)
    
    # Dilate the image to connect nearby components of the figure
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (50, 50))
    dilated = cv2.dilate(thresh, kernel, iterations=1)
    
    # Find contours
    contours, _ = cv2.findContours(dilated, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    
    # Find the contour closest to the caption
    best_contour = None
    min_dist = float('inf')
    
    for cnt in contours:
        x, y, w, h = cv2.boundingRect(cnt)
        if w < 50 or h < 50: # ignore tiny noise
            continue
            
        # Distance from bottom of contour to top of caption
        dist = cap_y0 - (y + h)
        if dist >= -20 and dist < min_dist: # allow slight overlap
            min_dist = dist
            best_contour = cnt
            
    if best_contour is not None:
        x, y, w, h = cv2.boundingRect(best_contour)
        
        pad = 20
        crop_y0 = max(0, y - pad)
        crop_y1 = min(img_cv.shape[0], cap_y0 + int(caption_rect.height*scale) + pad)
        crop_x0 = max(0, x - pad)
        crop_x1 = min(img_cv.shape[1], x + w + pad)
        
        final_crop = img_cv[crop_y0:crop_y1, crop_x0:crop_x1]
        out_name = f"test_cv_fig_page_{page_num}.png"
        cv2.imwrite(out_name, final_crop)
        print(f"Saved {out_name}")
        
        # Save debug images
        cv2.imwrite(f"debug_dilated_page_{page_num}.png", dilated)
        cv2.imwrite(f"debug_thresh_page_{page_num}.png", thresh)
    else:
        print("No suitable contour found")

if __name__ == "__main__":
    extract_figure_cv("Vishram Singh Textbook of Anatomy Vol 1.pdf", 26)
