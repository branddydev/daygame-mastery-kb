"""Stage complete videos into the existing Google Drive folder using APFS clones.
Local presence is NOT proof of remote upload: verify through Drive metadata afterward.
"""
import json,os,pathlib,subprocess,time
ROOT=pathlib.Path(__file__).resolve().parents[1]
DEST=pathlib.Path(os.environ['DAYGAME_DRIVE_FOLDER'])
if not DEST.is_dir():raise SystemExit('Configured Drive folder is not mounted; do not create a substitute.')
lessons=json.loads((ROOT/'sources/lesson-details.json').read_text())
expected={l['url'].split('/')[-1] for l in lessons if any(m['tag']=='SOURCE' for m in l['media'])}
staged={};errors={}
while set(staged)<expected:
 for ident in sorted(expected-set(staged)):
  src=ROOT/'media/videos'/f'{ident}.mp4'
  if not src.exists():continue
  dst=DEST/('8005576-introduccion.mp4' if ident=='8005576' else src.name)
  if not dst.exists():
   result=subprocess.run(['cp','-c','-n',str(src),str(dst)],capture_output=True,text=True)
   if result.returncode:
    errors[ident]=result.stderr[-500:];continue
  if dst.stat().st_size!=src.stat().st_size:
   errors[ident]='Destination size differs; not overwritten.';continue
  staged[ident]={'destination_name':dst.name,'bytes':src.stat().st_size,'remote_verified':False}
  errors.pop(ident,None)
  print('Staged',ident,flush=True)
 (ROOT/'manifests/drive-staging.json').write_text(json.dumps({'staged':staged,'errors':errors},indent=2))
 if set(staged)!=expected:time.sleep(10)
print('All 85 videos staged. Await remote verification.',flush=True)
