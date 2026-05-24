import os
from pathlib import Path

def create_html_gallery():
    dir_path = Path("images_vol1_final")
    if not dir_path.exists():
        print(f"Directory {dir_path} not found.")
        return
        
    files = sorted([f for f in os.listdir(dir_path) if f.endswith('.png')])
    
    html = """
    <html>
    <head>
        <title>All Final Extracted Images</title>
        <style>
            body { font-family: sans-serif; background: #f0f0f0; margin: 20px; }
            .gallery { display: flex; flex-wrap: wrap; gap: 20px; justify-content: center; }
            .card { background: white; padding: 15px; border-radius: 8px; box-shadow: 0 2px 5px rgba(0,0,0,0.1); max-width: 600px; display: flex; flex-direction: column; align-items: center; }
            .card img { max-width: 100%; max-height: 800px; object-fit: contain; border: 1px solid #ddd; }
            .title { font-weight: bold; margin-bottom: 10px; font-size: 1.2em; }
        </style>
    </head>
    <body>
        <h1 style="text-align: center;">Final Images Gallery (Total: """ + str(len(files)) + """)</h1>
        <div class="gallery">
    """
    
    for f in files:
        html += f"""
            <div class="card">
                <div class="title">{f}</div>
                <img loading="lazy" src="{dir_path}/{f}" />
            </div>
        """
        
    html += """
        </div>
    </body>
    </html>
    """
    
    with open("gallery.html", "w", encoding="utf-8") as file:
        file.write(html)
        
    print("Gallery generated at gallery.html.")

if __name__ == "__main__":
    create_html_gallery()
