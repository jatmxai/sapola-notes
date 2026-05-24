import fitz
import sys
from pathlib import Path

def manual_extract():
    pdf_path = "Vishram Singh Textbook of Anatomy Vol 3.pdf"
    output_dir = Path("images_vol3")
    doc = fitz.open(pdf_path)
    dpi = 220
    
    print("Manually extracting missing figures for Vol 3...")
    
    # Define crops as (page_index, rect)
    manual_crops = {
        "fig_13_001.png": (130, fitz.Rect(0, doc[130].rect.height / 2, doc[130].rect.width, doc[130].rect.height)),
        "fig_13_002.png": (196, fitz.Rect(0, doc[196].rect.height / 2, doc[196].rect.width, doc[196].rect.height)),
        "fig_13_003.png": (197, fitz.Rect(0, 0, doc[197].rect.width, doc[197].rect.height / 2)),
        "fig_13_004.png": (198, fitz.Rect(0, 0, doc[198].rect.width, doc[198].rect.height / 2)),
        "fig_13_008.png": (202, fitz.Rect(0, doc[202].rect.height / 2, doc[202].rect.width, doc[202].rect.height)),
        "fig_15_011.png": (241, fitz.Rect(0, doc[241].rect.height / 2, doc[241].rect.width, doc[241].rect.height)),
        "fig_19_006.png": (299, fitz.Rect(0, doc[299].rect.height / 2, doc[299].rect.width, doc[299].rect.height)),
        "fig_21_012.png": (337, fitz.Rect(0, 0, doc[337].rect.width / 2, doc[337].rect.height / 2)),
        "fig_21_013.png": (337, fitz.Rect(doc[337].rect.width / 2, 0, doc[337].rect.width, doc[337].rect.height / 2)),
        "fig_21_014.png": (337, fitz.Rect(0, doc[337].rect.height / 2, doc[337].rect.width, doc[337].rect.height)),
        "fig_22_002.png": (348, fitz.Rect(0, doc[348].rect.height / 2, doc[348].rect.width, doc[348].rect.height)),
        "fig_22_003.png": (349, fitz.Rect(0, 0, doc[349].rect.width, doc[349].rect.height / 2)),
    }
    
    for figname, (page_index, rect) in manual_crops.items():
        try:
            page = doc[page_index]
            pix = page.get_pixmap(clip=rect, dpi=dpi)
            pix.save(str(output_dir / figname))
            print(f"Extracted {figname}")
        except Exception as e:
            print(f"Failed to extract {figname}: {e}")

if __name__ == "__main__":
    manual_extract()