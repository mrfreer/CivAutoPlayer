from pathlib import Path
from html.parser import HTMLParser
import hashlib,json,re,shutil,subprocess
ROOT=Path(__file__).resolve().parents[1]
class Check(HTMLParser):
    def __init__(self):super().__init__();self.ids=[]
    def handle_starttag(self,tag,attrs):
        self.ids.extend(value for key,value in attrs if key=='id')
page=ROOT/'telemetry_project.html';text=page.read_text(encoding='utf-8')
check=Check();check.feed(text);assert len(check.ids)==len(set(check.ids))
assert all(name in check.ids for name in ('game','state','freshness','pause','turn','year','archive-download','archive-download-status','activity'))
assert text.index('aria-label="Live server game"')<text.index('Four approaches')
stage=ROOT/'build/live-homepage';stage.mkdir(exist_ok=True)
shutil.copyfile(page,stage/page.name);shutil.copyfile(ROOT/'deploy/digitalocean/activate_live_homepage.py',stage/'activate_live_homepage.py')
script=stage/'homepage.js';script.write_text('\n'.join(re.findall(r'<script>(.*?)</script>',text,re.S)),encoding='utf-8')
node=shutil.which('node')
if node:subprocess.run([node,'--check',str(script)],check=True)
prior=json.loads((ROOT/'build/live-view-stage/manifest.json').read_text())
manifest=dict(before=prior['staged']['telemetry_project.html'],after=hashlib.sha256(page.read_bytes()).hexdigest())
(stage/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(dict(unique_ids=True,live_game_above_project_details=True,javascript_syntax_checked=bool(node),stage=str(stage))))
