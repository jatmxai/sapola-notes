import fitz
import re

def check_general_anatomy_captions():
    pdf_path = "General Anatomy by Vishram Singh - 2nd Edition-compressed.pdf"
    doc = fitz.open(pdf_path)
    
    print(f"Scanning first 50 pages of {pdf_path} for caption formats...")
    
    # We will look for anything that starts with Fig, Figure, Diagram, etc.
    general_re = re.compile(r"(?:Fig|Figure)\s*\.?\s*\d+[\.\-:]\d+", re.IGNORECASE)
    
    found = 0
    for page_num in range(min(50, len(doc))):
        page = doc[page_num]
        text = page.get_text()
        
        matches = general_re.finditer(text)
        for m in matches:
            # Print the context around the match
            start = max(0, m.start() - 10)
            end = min(len(text), m.end() + 30)
            print(f"Page {page_num+1}: {text[start:end].replace(chr(10), ' ')}")
            found += 1
            if found > 15:
                return

if __name__ == "__main__":
    check_general_anatomy_captions()
