import os
from PIL import Image

dir_path = "temp_test_images"
for f in os.listdir(dir_path):
    if f.endswith(".png"):
        path = os.path.join(dir_path, f)
        img = Image.open(path)
        print(f"{f}: {img.size[0]}x{img.size[1]}")
