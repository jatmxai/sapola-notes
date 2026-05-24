#!/usr/bin/env python3
import csv
import sys
from pathlib import Path
import fitz  # PyMuPDF

def apply_boundaries(pdf_path: Path, csv_path: Path, output_pdf: Path):
    doc = fitz.open(pdf_path)
    
    # Read all figures from CSV
    figures_by_page = {}
    with csv_path.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            page_no = int(row["page_no"])
            if page_no not in figures_by_page:
                figures_by_page[page_no] = []
            figures_by_page[page_no].append(row)
            
    print(f"Applying boundaries for {sum(len(figs) for figs in figures_by_page.values())} figures...")

    # Apply red boxes to pages
    for page_no, figures in figures_by_page.items():
        page = doc[page_no - 1]
        page_height = page.rect.height
        page_width = page.rect.width
        
        for fig in figures:
            cap_y1 = page_height - float(fig["caption_distance_from_bottom"])
            top_y0 = page_height - float(fig["image_top_distance_from_bottom"])
            
            column = fig["column"]
            
            if column == "left":
                x0, x1 = page.rect.x0, page_width / 2.0
            elif column == "right":
                x0, x1 = page_width / 2.0, page.rect.x1
            else:
                x0, x1 = page.rect.x0, page.rect.x1
                
            # Draw solid red rectangle boundary
            rect = fitz.Rect(x0, top_y0, x1, cap_y1)
            page.draw_rect(rect, color=(1, 0, 0), width=2)
            
            # Optional: Add small text label to identify the figure
            page.insert_text(fitz.Point(x0 + 5, top_y0 + 10), fig["figname"], color=(1, 0, 0), fontsize=10)

    # Save the modified PDF
    doc.save(output_pdf)
    doc.close()
    print(f"Successfully saved annotated PDF to {output_pdf}")

if __name__ == "__main__":
    pdf = Path("vol1_anatomy_ocr.pdf")
    csv_file = Path("figure_locations.csv")
    out_pdf = Path("Vishram Singh Textbook of Anatomy Vol 1_bounded.pdf")
    
    if not pdf.exists():
        print(f"Error: {pdf} not found.")
        sys.exit(1)
        
    if not csv_file.exists():
        print(f"Error: {csv_file} not found.")
        sys.exit(1)
        
    apply_boundaries(pdf, csv_file, out_pdf)
