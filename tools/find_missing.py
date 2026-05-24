import fitz
import re

def find_missing(pdf_path):
    doc = fitz.open(pdf_path)
    
    missing_figs = ["13.1", "13.2", "13.3", "13.4", "13.8", "15.11", "19.6", "21.12", "21.13", "21.14", "22.2", "22.3"]
    
    print(f"Searching for missing figures in {pdf_path}...")
    
    for missing in missing_figs:
        ch, fig = missing.split('.')
        # Loose regex to account for OCR errors
        loose_re = re.compile(rf"Fig[.\s]*{ch}[.\s]*{fig}", re.IGNORECASE)
        found = False
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            text = page.get_text()
            
            if loose_re.search(text):
                print(f"Found something like Fig {missing} on page {page_num + 1}")
                found = True
                break
                
        if not found:
            print(f"Could not find Fig {missing} using text search.")

if __name__ == "__main__":
    find_missing("Vishram Singh Textbook of Anatomy Vol 3.pdf")