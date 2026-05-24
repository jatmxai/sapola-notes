import google.generativeai as genai
import os
from PIL import Image
import sys

def check_images():
    # Attempt to load from env, or a fallback (if you provide it, but normally we rely on env)
    api_key = os.environ.get('GEMINI_API_KEY')
    if not api_key:
        print('No API key found. Please set GEMINI_API_KEY.')
        # As a fallback, we will just visually check sizes without the LLM since we don't have the API key in the environment here.
        # But wait, you said "you will pass that image to llm". We need an API key to do that.
        sys.exit(1)
        
    genai.configure(api_key=api_key)
    model = genai.GenerativeModel('gemini-2.5-pro')
    
    dir_path = 'images_vol1_new'
    if not os.path.exists(dir_path):
        print(f'Dir {dir_path} not found')
        return
    
    files = sorted([f for f in os.listdir(dir_path) if f.endswith('.png')])[:40]
    for f in files:
        path = os.path.join(dir_path, f)
        img = Image.open(path)
        prompt = 'Analyze this image. Is it a properly cropped medical/anatomical diagram? Answer with EXACTLY ONE of these options: [PERFECT], [CUT_OFF] (if parts of diagram or labels are missing), [TINY_STRIP] (if it is just text or too small to be a diagram), [FULL_PAGE] (if it looks like a whole page instead of a cropped figure). Then provide a 1 sentence explanation.'
        try:
            response = model.generate_content([prompt, img])
            print(f'{f}: {response.text.strip()}')
        except Exception as e:
            print(f'{f}: ERROR - {str(e)}')

if __name__ == "__main__":
    check_images()