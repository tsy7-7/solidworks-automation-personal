"""Build a release from clean, committed sources; never publishes to GitHub."""
from __future__ import annotations
import datetime,hashlib,json,pathlib,subprocess,zipfile

ROOT=pathlib.Path(__file__).resolve().parents[1]
def git(*args):return subprocess.check_output(['git','-C',str(ROOT),*args])

def main():
    if git('status','--porcelain').strip():raise SystemExit('Commit or discard tracked changes before building a release.')
    commit=git('rev-parse','HEAD').decode().strip()
    date=git('show','-s','--format=%cI','HEAD').decode().strip()
    spec=json.loads(git('show','HEAD:release.json'))
    name='solidworks-automation-personal-'+spec['release_version']
    folder=ROOT/'dist';folder.mkdir(exist_ok=True)
    archive=folder/(name+'.zip')
    with archive.open('wb') as output:
        subprocess.run(['git','-C',str(ROOT),'archive','--format=zip','--prefix='+name+'/','HEAD'],stdout=output,check=True)
    info={'repository':'tsy7-7/solidworks-automation-personal','source_commit':commit,
          'source_commit_date':date,'release_version':spec['release_version'],
          'skill_distribution_id':spec['skill_distribution_id'],
          'upstream_repository':'wzyn20051216/solidworks-automation-skill',
          'upstream_baseline':'local optimized 1.2.0 snapshot; exact upstream commit unknown',
          'license':'MIT'}
    stamp=datetime.datetime.fromisoformat(date).timetuple()[:6]
    entry=zipfile.ZipInfo(name+'/RELEASE-INFO.json',stamp)
    entry.compress_type=zipfile.ZIP_DEFLATED
    entry.external_attr=0o100644<<16
    with zipfile.ZipFile(archive,'a',compression=zipfile.ZIP_DEFLATED) as z:
        z.writestr(entry,json.dumps(info,ensure_ascii=False,indent=2)+'\n')
    with zipfile.ZipFile(archive) as z:
        if z.testzip():raise SystemExit('ZIP CRC verification failed')
        manifest=json.loads(z.read(name+'/MANIFEST.json'))
        for item in manifest['files']:
            blob=z.read(name+'/'+item['path'])
            if hashlib.sha256(blob).hexdigest()!=item['sha256']:raise SystemExit('Archive mismatch: '+item['path'])
    digest=hashlib.sha256(archive.read_bytes()).hexdigest()
    (folder/(archive.name+'.sha256')).write_text(digest+'  '+archive.name+'\n',encoding='ascii')
    (folder/'release-info.json').write_text(json.dumps({**info,'archive_sha256':digest,'archive_bytes':archive.stat().st_size},ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'archive':str(archive),'source_commit':commit,'sha256':digest,'bytes':archive.stat().st_size,'manifest':'pass'},ensure_ascii=False))

if __name__=='__main__':main()
