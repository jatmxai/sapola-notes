import fitz
import re
import sys
from pathlib import Path

FIGURE_RE = re.compile(r"\bFig\.\s*(\d{1,2})\.(\d{1,3})", re.IGNORECASE)

def is_label_candidate(text: str) -> bool:
    if not text:
        return False
    if "Fig." in text or "fig." in text:
        return False
    if len(text) > 200:
        return False
        
    letters = [char for char in text if char.isalpha()]
    if letters and sum(1 for char in letters if char.isupper()) / len(letters) > 0.85:
        return False
        
    paragraph_words = {
        "the", "these", "this", "that", "therefore", "however", "because", "which", "whereas", "it", "they", "in", "a", "an", "is", "are"
    }
    
    words = text.split()
    if not words: return True
    
    first_word = words[0].strip(".,:;").lower()
    
    # If it starts with a common paragraph word, it's a paragraph
    if first_word in paragraph_words and len(words) > 5:
        return False
        
    # If there are many lowercase common words, it's likely a paragraph
    common_word_count = sum(1 for w in words if w.strip(".,:;").lower() in paragraph_words)
    if common_word_count > 3 and len(words) > 10:
        return False
        
    return True

def is_header_or_footer(rect, page_height):
    if rect.y1 < page_height * 0.08:
        return True
    if rect.y0 > page_height * 0.92:
        return True
    return False

def extract_diagrams_ocr(pdf_path, output_dir):
    pdf_file = Path(pdf_path)
    if not pdf_file.exists():
        print(f"Error: Could not find {pdf_file}")
        sys.exit(1)
        
    doc = fitz.open(pdf_file)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    success_count = 0
    
    print(f"Scanning {pdf_file.name} using OCR text bounding...")
    
    for page_num in range(len(doc)):
        page = doc[page_num]
        
        blocks = page.get_text("dict")["blocks"]
        text_blocks = [b for b in blocks if b["type"] == 0]
        
        page_height = page.rect.height
        page_width = page.rect.width
        midpoint = page_width / 2

        for index, block in enumerate(text_blocks):
            text = "".join(s["text"] for l in block["lines"] for s in l["spans"]).strip()
            match = FIGURE_RE.search(text)
            if not match:
                continue
                
            figname = f"fig_{match.group(1).zfill(2)}_{match.group(2).zfill(3)}.png"
            cap_rect = fitz.Rect(block["bbox"])
            
            if cap_rect.width > page_width * 0.55:
                col_x0, col_x1 = 0, page_width
            elif (cap_rect.x0 + cap_rect.x1)/2 < midpoint:
                col_x0, col_x1 = 0, midpoint
            else:
                col_x0, col_x1 = midpoint, page_width
                
            ceiling_y = 0
            
            for other_block in text_blocks:
                other_rect = fitz.Rect(other_block["bbox"])
                other_text = "".join(s["text"] for l in other_block["lines"] for s in l["spans"]).strip()
                
                if is_header_or_footer(other_rect, page_height):
                    if ceiling_y == 0: 
                        ceiling_y = other_rect.y1
                    continue
                    
                if other_rect.y1 < cap_rect.y0 - 5: 
                    if max(0, min(other_rect.x1, col_x1) - max(other_rect.x0, col_x0)) > 20:
                        # Treat it as a ceiling IF it's NOT a label
                        if not is_label_candidate(other_text) or "Table" in other_text[:15]:
                            if other_rect.y1 > ceiling_y:
                                ceiling_y = other_rect.y1
            
            # The crop is the space between the paragraph above and the caption
            diagram_rect = fitz.Rect(col_x0, ceiling_y, col_x1, cap_rect.y0)
            
            if diagram_rect.height < 30 or diagram_rect.width < 30:
                continue
                
            pix = page.get_pixmap(clip=diagram_rect, dpi=200)
            
            out_path = output_dir / figname
            dup_idx = 1
            while out_path.exists():
                dup_idx += 1
                name_parts = figname.split('.')
                new_name = f"{name_parts[0]}_dup{dup_idx}.{name_parts[1]}"
                out_path = output_dir / new_name
                
            pix.save(str(out_path))
            success_count += 1

    print(f"\nDone! Extracted {success_count} diagrams to '{output_dir.name}'.")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("pdf", help="Path to PDF")
    parser.add_argument("--out", default="images_ocr_final", help="Output directory")
    args = parser.parse_args()
    
    extract_diagrams_ocr(args.pdf, args.out)
