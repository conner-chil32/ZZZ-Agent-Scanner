"""Draw the pictures in src/scenes from scenes.js. Run it again after changing a scene. Needs Playwright's Chromium."""
import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent
OUT=HERE.parents[1]/'src'/'scenes'

def draw(names=None):
    """Draw some scenes, or all of them. Returns their colors."""
    with sync_playwright() as p,p.chromium.launch() as browser:
        page=browser.new_page(viewport=dict(width=1310,height=820),device_scale_factor=1.5)
        page.set_content('<body style="margin:0;overflow:hidden">')
        page.add_script_tag(path=str(HERE/'scenes.js'))
        found=page.evaluate('Object.fromEntries(Object.entries(SCENES).map(([k,v])=>[k,v.c]))')
        for name in names or []:
            page.evaluate('n=>show(n)',name)
            Image.open(io.BytesIO(page.screenshot())).convert('RGB').save(OUT/(name+'.webp'),quality=80,method=6)
        return found

if __name__=='__main__':
    OUT.mkdir(exist_ok=True)
    colors=draw()
    names=sys.argv[1:] or list(colors)
    with ThreadPoolExecutor(4) as pool:list(pool.map(draw,[names[i::4] for i in range(4)]))
    (OUT/'scenes.json').write_text('{\n'+',\n'.join(f'  {json.dumps(k)}: {json.dumps(v)}' for k,v in colors.items())+'\n}\n',encoding='utf8')
    print(len(names),'scenes,',sum(f.stat().st_size for f in OUT.glob('*.webp'))//1024,'KB')
