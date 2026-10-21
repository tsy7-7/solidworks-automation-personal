"""Local publication checks; no external writes and no SolidWorks connection."""
import ast,hashlib,json,pathlib,re,urllib.parse
ROOT=pathlib.Path(__file__).resolve().parents[1]
SKIP={'.git','__pycache__','.pytest_cache','dist','node_modules','.venv','generated'}
TEXT={'.md','.py','.json','.js','.cjs','.yaml','.yml','.ps1','.txt','.toml','.html','.css','.cs','.rs','.xml'}
def selected():return [p for p in ROOT.rglob('*') if p.is_file() and not any(x in SKIP for x in p.relative_to(ROOT).parts)]

def main():
    files=selected();leaks=[];secrets=[];syntax=0
    for p in files:
        if p.suffix.lower() not in TEXT:continue
        text=p.read_text(encoding='utf-8-sig')
        if p.suffix=='.py':ast.parse(text,filename=str(p.relative_to(ROOT)));syntax+=1
        if re.search(r'[Cc]:[/\\]Users[/\\]'+re.escape('t'+'sy')+r'[/\\]',text):leaks.append(p.relative_to(ROOT).as_posix())
        if re.search(r'\b(?:sk-[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{30,})',text):secrets.append(p.relative_to(ROOT).as_posix())
    if leaks or secrets:raise AssertionError({'personal_paths':leaks,'credential_markers':secrets})
    upstream=(ROOT/'licenses/UPSTREAM-MIT.txt').read_text(encoding='utf-8-sig')
    assert 'Copyright (c) 2026 SolidWorks Automation Skill Contributors' in upstream
    assert 'The above copyright notice and this permission notice' in upstream
    assert 'Copyright (c) 2026 tsy7-7' in (ROOT/'LICENSE').read_text(encoding='utf-8')
    assert 'https://github.com/wzyn20051216/solidworks-automation-skill' in (ROOT/'README.md').read_text(encoding='utf-8')
    assert not (ROOT/'solidworks-automation/apps/workbench-ui').exists()
    broken=[]
    critical=[ROOT/p for p in ('README.md','NOTICE.md','UPSTREAM.md','CONTRIBUTING.md','docs/guide.zh-CN.md','docs/installation.zh-CN.md','solidworks-automation/SKILL.md','solidworks-automation/references/parametric-and-resumable-modeling.md')]
    for p in critical:
        text=re.sub(r'```.*?```','',p.read_text(encoding='utf-8'),flags=re.S)
        for target in re.findall(r'!?\[[^\]]*\]\(([^)]+)\)',text):
            target=target.strip().strip('<>')
            if re.match(r'^[A-Za-z][A-Za-z0-9+.-]*:',target) or target.startswith('#'):continue
            relative=urllib.parse.unquote(target.split('#')[0])
            if relative and not (p.parent/relative).exists():broken.append((p.relative_to(ROOT).as_posix(),target))
    if broken:raise AssertionError({'broken_critical_links':broken})
    manifest=json.loads((ROOT/'MANIFEST.json').read_text(encoding='utf-8'))
    for item in manifest['files']:
        assert hashlib.sha256((ROOT/item['path']).read_bytes()).hexdigest()==item['sha256'],item['path']
    print(json.dumps({'files':len(files),'python_syntax':syntax,'personal_path_leaks':len(leaks),'credential_markers':len(secrets),'critical_links':'pass','attribution':'pass','runtime_manifest_files':len(manifest['files'])},ensure_ascii=False))

if __name__=='__main__':main()
