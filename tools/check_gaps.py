import os
import re
from collections import defaultdict

def check_consecutive_gaps():
    img_dir = "images_vol3"
    
    if not os.path.exists(img_dir):
        print(f"Error: {img_dir} does not exist.")
        return
        
    actual_files = [f for f in os.listdir(img_dir) if f.endswith('.png')]
    
    # Dictionary to store figures by chapter: { chapter_num: [fig_num1, fig_num2, ...] }
    figures_by_chapter = defaultdict(set)
    
    # Parse the file names
    for f in actual_files:
        # Pattern: fig_01_001.png or fig_01_001_a.png or fig_01_001_dup2.png
        match = re.match(r"fig_(\d{2})_(\d{3})", f)
        if match:
            chapter = int(match.group(1))
            figure = int(match.group(2))
            figures_by_chapter[chapter].add(figure)
            
    total_expected = 0
    total_gaps = []
            
    print(f"--- GAP ANALYSIS FOR DIRECTORY: {img_dir} ---")
    
    # Analyze each chapter
    for chapter in sorted(figures_by_chapter.keys()):
        figures = sorted(list(figures_by_chapter[chapter]))
        if not figures:
            continue
            
        max_fig = max(figures)
        total_expected += max_fig
        
        # Check for gaps between 1 and max_fig
        chapter_gaps = []
        for i in range(1, max_fig + 1):
            if i not in figures:
                chapter_gaps.append(i)
                total_gaps.append(f"Fig. {chapter}.{i}")
                
        print(f"Chapter {chapter:02d}: Extracted {len(figures)} figures. Max is Fig. {chapter}.{max_fig}.")
        if chapter_gaps:
            print(f"   -> WARNING: Missing {len(chapter_gaps)} figures: {chapter_gaps}")
        else:
            print("   -> OK: No gaps detected.")
            
    print(f"\n--- SUMMARY ---")
    print(f"Total Theoretical Figures (sum of max per chapter): {total_expected}")
    print(f"Total Extracted Unique Figures: {sum(len(v) for v in figures_by_chapter.values())}")
    
    if total_gaps:
        print(f"\nThere are {len(total_gaps)} absolute gaps missing from the extracted files:")
        for g in total_gaps:
            print(f"  - {g}")
    else:
        print("\nSUCCESS! No consecutive gaps were found. You have every figure!")

if __name__ == "__main__":
    check_consecutive_gaps()
