"""Assemble a private Windows distribution from the tested local environment."""
from pathlib import Path
import sys, shutil

repo = Path(__file__).resolve().parents[1]
src = repo/'src'
windows = repo/'packaging/windows'
root = repo.parent
lab = '--lab' in sys.argv
dest = root/('SlideLens-Lab' if lab else 'SlideLens-Scan')
runtime = dest/'runtime'
runtime.mkdir(exist_ok=True, parents=True)
(dest/'Inbox').mkdir(exist_ok=True)
base = Path(sys.base_prefix)
ignore = shutil.ignore_patterns('__pycache__','site-packages','*.pyc','bin','resvg_py*','*.pth')
def copy(p, target):
    if p.is_dir():
        shutil.copytree(p,target/p.name,dirs_exist_ok=True,ignore=ignore)
    else:
        shutil.copy2(p,target/p.name)

for name in ['Lib','DLLs','python.exe','LICENSE.txt','python3.dll','python312.dll','vcruntime140.dll','vcruntime140_1.dll']:
    copy(base/name, runtime)
packages = runtime/'packages'
packages.mkdir(exist_ok=True)
for folder in [root/'deps',root/'ocr-deps']:
    shutil.copytree(folder,packages,dirs_exist_ok=True,ignore=ignore)
if lab:
    for folder in [root/'lab-deps',root/'mcp-deps']:
        shutil.copytree(folder,packages,dirs_exist_ok=True,
                        ignore=lambda d,files: ignore(d,files)|{f for f in files if f.startswith('pypdf')})
for p in (base/'Lib/site-packages').iterdir():
    if p.name.startswith(('numpy','pillow-')) or p.name=='PIL':
        copy(p,packages)
(runtime/'python312._pth').write_text('.\nLib\nDLLs\npackages\npackages/win32\npackages/win32/lib\n../app\n',encoding='ascii')
app = dest/'app'
app.mkdir(exist_ok=True)
modules = ['slidelens.py','screen_scan.py','text_scan.py','batch_scan.py','enable_heic.py']
if lab:
    modules += ['reconstruct.py','lab_export.py','lab_run.py','lab_mcp.py']
for name in modules:
    copy(src/name,app)
files = [repo/'LICENSE',windows/'Scan.cmd',windows/'Enable-HEIC.cmd',windows/'使用说明.txt']
extras = []
if lab:
    for name in ['SKILL.md','agents/openai.yaml','scripts/call.py']:
        path = Path('skills/ppt-scan-review')/name
        (dest/path).parent.mkdir(parents=True,exist_ok=True)
        copy(repo/path,(dest/path).parent)
        extras.append(dest/path)
    copy(root/'model-cache/rec3.onnx',app)
    extras.append(app/'rec3.onnx')
    files.extend([windows/'Lab.cmd',repo/'docs/Lab.md',repo/'docs/mcp.example.toml'])
for file in files:
    copy(file,dest)
    extras.append(dest/file.name)
if '--quick' in sys.argv:
    sys.exit(0)

# Package only the program. Never include local photos, reports or Inbox contents.
import zipfile
with zipfile.ZipFile(root/(dest.name+'-Windows-x64.zip'),'w',zipfile.ZIP_DEFLATED,compresslevel=3) as z:
    z.mkdir(dest.name+'/Inbox/')
    for p in [*(app/name for name in modules),*extras,*runtime.rglob('*')]:
        if p.is_file() and '__pycache__' not in p.parts:
            z.write(p,p.relative_to(root))
