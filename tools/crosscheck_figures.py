#!/usr/bin/env python3
import csv
import sys
from pathlib import Path
import fitz  # PyMuPDF

def draw_crosscheck(pdf_path: Path, csv_path: Path, page_to_check: int, output_img: Path):
    # Read CSV for the specific page
    figures_on_page = []
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            if int(row["page_no"]) == page_to_check:
                figures_on_page.append(row)
                
    if not figures_on_page:
        print(f"No figures found in CSV for page {page_to_check}.")
        return

    doc = fitz.open(pdf_path)
    page_index = page_to_check - 1
    page = doc[page_index]
    page_height = page.rect.height
    
    # Draw annotations
    for fig in figures_on_page:
        cap_y1 = page_height - float(fig["caption_distance_from_bottom"])
        top_y0 = page_height - float(fig["image_top_distance_from_bottom"])
        
        column = fig["column"]
        figname = fig["figname"]
        
        if column == "left":
            x0, x1 = page.rect.x0, page.rect.width / 2.0
        elif column == "right":
            x0, x1 = page.rect.width / 2.0, page.rect.x1
        else:
            x0, x1 = page.rect.x0, page.rect.x1
            
        # Draw red line for Top Boundary
        page.draw_line(fitz.Point(x0, top_y0), fitz.Point(x1, top_y0), color=(1, 0, 0), width=2)
        page.insert_text(fitz.Point(x0 + 10, top_y0 - 5), f"{figname} TOP", color=(1, 0, 0), fontsize=10)
        
        # Draw blue line for Caption Bottom
        page.draw_line(fitz.Point(x0, cap_y1), fitz.Point(x1, cap_y1), color=(0, 0, 1), width=2)
        page.insert_text(fitz.Point(x0 + 10, cap_y1 + 12), f"{figname} CAPTION BOTTOM", color=(0, 0, 1), fontsize=10)
        
        # Draw green bounding box for the whole figure area
        rect = fitz.Rect(x0, top_y0, x1, cap_y1)
        page.draw_rect(rect, color=(0, 1, 0), width=1, dashes="[3 3]")
        
    # Render and save
    pix = page.get_pixmap(dpi=150)
    pix.save(output_img)
    print(f"Saved cross-check image for page {page_to_check} to {output_img}")
    doc.close()

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python tools/crosscheck_figures.py <page_no> <output_image_name>")
        sys.exit(1)
        
    page_no = int(sys.argv[1])
    out_img = Path(sys.argv[2])
    
    pdf = Path("Vishram Singh Textbook of Anatomy Vol 1.pdf")
    csv_file = Path("figure_locations.csv")
    
    draw_crosscheck(pdf, csv_file, page_no, out_img)
