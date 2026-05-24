import cv2
import os
import numpy as np
from pathlib import Path

def evaluate_images(dir_path):
    dir_path = Path(dir_path)
    if not dir_path.exists():
        print(f"Directory {dir_path} not found.")
        return
        
    files = sorted([f for f in os.listdir(dir_path) if f.endswith('.png')])
    
    stats = {
        "PERFECT": 0,
        "FULL_PAGE": 0,
        "TINY_STRIP": 0,
        "CUT_OFF": 0,
        "EMPTY": 0
    }
    
    print(f"Evaluating {len(files)} images in {dir_path}...")
    
    for f in files:
        img_path = str(dir_path / f)
        img = cv2.imread(img_path, cv2.IMREAD_GRAYSCALE)
        
        if img is None:
            print(f"{f}: ERROR reading image")
            continue
            
        h, w = img.shape
        
        # Check 1: Size heuristics
        if h > 1400: # Typical full page height at 220 DPI is ~3300. 1400+ is too large for a single column figure.
            stats["FULL_PAGE"] += 1
            continue
            
        if h < 100:
            stats["TINY_STRIP"] += 1
            continue
            
        # Check 2: Content checking
        # Threshold to find dark pixels (drawing lines)
        _, thresh = cv2.threshold(img, 240, 255, cv2.THRESH_BINARY_INV)
        
        # Are there any pixels at all?
        if cv2.countNonZero(thresh) == 0:
            stats["EMPTY"] += 1
            continue
            
        # Check 3: Cut-off detection
        # We look at the top 10 pixels of the image. If there are a significant number
        # of dark pixels right on the absolute top edge, the image was likely cut off mid-drawing.
        # (A properly cropped image should have some white space padding at the top)
        
        top_strip = thresh[0:5, :] # Top 5 pixels
        
        # Calculate percentage of dark pixels in the top strip
        top_pixels = cv2.countNonZero(top_strip)
        total_top_pixels = top_strip.shape[0] * top_strip.shape[1]
        
        top_density = top_pixels / total_top_pixels
        
        # If more than 5% of the absolute top boundary is ink, it's cut off
        if top_density > 0.05:
            stats["CUT_OFF"] += 1
        else:
            stats["PERFECT"] += 1
            
    print("\n--- EVALUATION RESULTS ---")
    print(f"Total Evaluated: {len(files)}")
    print(f"Likely Perfect : {stats['PERFECT']} ({stats['PERFECT']/len(files)*100:.1f}%)")
    print(f"Cut Off (Top)  : {stats['CUT_OFF']} ({stats['CUT_OFF']/len(files)*100:.1f}%)")
    print(f"Tiny Strips    : {stats['TINY_STRIP']} ({stats['TINY_STRIP']/len(files)*100:.1f}%)")
    print(f"Full Pages     : {stats['FULL_PAGE']} ({stats['FULL_PAGE']/len(files)*100:.1f}%)")
    print(f"Empty          : {stats['EMPTY']} ({stats['EMPTY']/len(files)*100:.1f}%)")

if __name__ == "__main__":
    import sys
    directory = sys.argv[1] if len(sys.argv) > 1 else "images_vol1_new"
    evaluate_images(directory)