import fitz
import sys
from tools.extract_pdf_figures import find_captions, nearby_graphics_for_caption, shrink_crop_to_graphics_and_caption, keep_nearby_label_text_only, previous_caption_boundary, expand_crop

doc = fitz.open("Vishram Singh Textbook of Anatomy Vol 1.pdf")
# Find page of fig_03_003
for page_idx in range(30, 50):
    page = doc[page_idx]
    captions = find_captions(page, None)
    for cap in captions:
        if cap.figure in [3, 4] and cap.chapter == 3:
            print(f"\n--- Processing fig 3.{cap.figure} on page {page_idx+1} ---")
            print(f"Caption bbox: {cap.bbox}")
            gu = nearby_graphics_for_caption(page, captions, cap)
            print("nearby_graphics:", gu)
            if gu is None:
                pr = page.rect
                top = previous_caption_boundary(captions, cap)
                gu = fitz.Rect(pr.x0, max(top, cap.bbox.y0 - 350), pr.x1, cap.bbox.y0)
                print("fallback band:", gu)
            gu_shrunk = shrink_crop_to_graphics_and_caption(page, gu, cap)
            print("shrunk:", gu_shrunk)
            gu_kept = keep_nearby_label_text_only(page, gu_shrunk, cap)
            print("kept text:", gu_kept)
            
            top_floor = max(previous_caption_boundary(captions, cap), cap.bbox.y0 - 550)
            print("top_floor:", top_floor)
            
            gu_kept.y0 = max(gu_kept.y0, top_floor)
            print("after top_floor:", gu_kept)
            final = expand_crop(page, gu_kept, cap, 18, True)
            print("final crop:", final)
