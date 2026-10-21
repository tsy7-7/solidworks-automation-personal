"""Refresh the committed distribution file manifest after intentional edits."""
import hashlib,json,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]
SKIP={'.git','dist','__pycache__','.pytest_cache','node_modules','.venv','venv','generated'}
spec=json.loads((ROOT/'release.json').read_text(encoding='utf-8'))
files=sorted(p for p in ROOT.rglob('*') if p.is_file() and p.name!='MANIFEST.json'
             and not any(x in SKIP for x in p.relative_to(ROOT).parts)
             and p.suffix.lower() not in {'.pyc','.pyo','.log'})
manifest={'distribution_id':spec['skill_distribution_id'],'repository_edition':spec['release_version'],
          'source_repository':'https://github.com/wzyn20051216/solidworks-automation-skill',
          'files':[{'path':p.relative_to(ROOT).as_posix(),'bytes':p.stat().st_size,
                    'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in files]}
(ROOT/'MANIFEST.json').write_bytes((json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode('utf-8'))
print('Manifest files:',len(files))
