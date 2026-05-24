import csv
import os

def check_missing_indices():
    csv_file = "figure_locations.csv"
    img_dir = "images_vol1_final"
    
    # 1. Read all expected figure names from the CSV we generated in the beginning
    expected_figures = set()
    with open(csv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            # Our extraction script normalizes names (e.g. "Fig. 1.1" -> "fig_01_001.png")
            # We need to parse the figname from the CSV to match the PNG format
            name = row["figname"] # e.g., "Fig. 1.1" or "Fig. 1.1a"
            import re
            match = re.search(r"Fig\.\s*(\d+)\.(\d+)([a-zA-Z]?)", name, re.IGNORECASE)
            if match:
                ch = int(match.group(1))
                fig = int(match.group(2))
                panel = match.group(3).lower() if match.group(3) else ""
                
                suffix = f"_{panel}" if panel else ""
                png_name = f"fig_{ch:02d}_{fig:03d}{suffix}.png"
                expected_figures.add(png_name)
    
    # 2. Read all actual PNG files in the output directory
    actual_files = set([f for f in os.listdir(img_dir) if f.endswith('.png')])
    
    # Handle duplicates (e.g. fig_01_001_dup2.png should count as having found fig_01_001)
    base_actual_files = set()
    for f in actual_files:
        base_name = re.sub(r"_dup\d+", "", f)
        base_actual_files.add(base_name)

    # 3. Find the missing ones
    missing = expected_figures - base_actual_files
    
    print(f"Total Expected Unique Figures: {len(expected_figures)}")
    print(f"Total Actual Unique Figures Extracted: {len(base_actual_files)}")
    print(f"Total Raw Files in Directory: {len(actual_files)}")
    
    if missing:
        print(f"\nYES, there are {len(missing)} missing indices!")
        print("Missing files:")
        for m in sorted(list(missing)):
            print(f"  - {m}")
    else:
        print("\nNO, there are 0 missing indices! Every figure in the index was successfully extracted.")

if __name__ == "__main__":
    check_missing_indices()
