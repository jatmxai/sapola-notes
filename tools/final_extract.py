import fitz
import re
import sys
from pathlib import Path

FIGURE_RE = re.compile(r"\bFig\.\s*(\d{1,2})\.(\d{1,3})", re.IGNORECASE)

def extract_diagrams(pdf_path, output_dir):
    pdf_file = Path(pdf_path)
    if not pdf_file.exists():
        print(f"Error: Could not find {pdf_file}")
        sys.exit(1)
        
    doc = fitz.open(pdf_file)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    success_count = 0
    
    print(f"Scanning {pdf_file.name} for figures...")
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        blocks = page.get_text("dict")["blocks"]
        text_blocks = [b for b in blocks if b["type"] == 0]
        
        for index, block in enumerate(text_blocks):
            text = "".join(s["text"] for l in block["lines"] for s in l["spans"]).strip()
            match = FIGURE_RE.search(text)
            
            if not match:
                continue
                
            figname = f"fig_{match.group(1).zfill(2)}_{match.group(2).zfill(3)}.png"
            cap_rect = fitz.Rect(block["bbox"])
            
            # Determine column (Left, Right, or Both)
            midpoint = page.rect.width / 2
            if cap_rect.width > page.rect.width * 0.55:
                col_x0, col_x1 = 0, page.rect.width
            elif (cap_rect.x0 + cap_rect.x1)/2 < midpoint:
                col_x0, col_x1 = 0, midpoint
            else:
                col_x0, col_x1 = midpoint, page.rect.width
                
            # Find the text block immediately above this caption in the same column
            ceiling_y = 0
            for other_block in text_blocks:
                other_rect = fitz.Rect(other_block["bbox"])
                if other_rect.y1 < cap_rect.y0 - 5: # Strictly above caption
                    # Check if it overlaps horizontally with our column bounds
                    if max(0, min(other_rect.x1, col_x1) - max(other_rect.x0, col_x0)) > 20:
                        if other_rect.y1 > ceiling_y:
                            ceiling_y = other_rect.y1
            
            # Form the crop box between the text paragraph above and the caption below
            diagram_rect = fitz.Rect(col_x0, ceiling_y, col_x1, cap_rect.y0)
            
            # Check if crop is valid (ignore impossibly small strips)
            if diagram_rect.height < 30 or diagram_rect.width < 30:
                continue
                
            # Extract JUST this specific bounded rectangle as an image
            pix = page.get_pixmap(clip=diagram_rect, dpi=200)
            
            out_path = output_dir / figname
            pix.save(out_path)
            # print(f"Successfully extracted {figname} from Page {page_num + 1}")
            success_count += 1

    print(f"\nDone! Extracted a total of {success_count} diagrams to the '{output_dir.name}' folder.")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Extract cropped diagrams from a scanned PDF")
    parser.add_argument("pdf", help="Path to the PDF file")
    parser.add_argument("--out", default="extracted_figures", help="Output directory")
    args = parser.parse_args()
    
    extract_diagrams(args.pdf, args.out)
