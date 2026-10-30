"""Upload finished videos through an existing rclone remote, without syncing/deleting."""
import json,pathlib,subprocess,time
ROOT=pathlib.Path(__file__).resolve().parents[1]
FOLDER='1zWYFccVMVVDuw8dy5agHRiSKB7MUB2SP'
expected={l['url'].split('/')[-1] for l in json.loads((ROOT/'sources/lesson-details.json').read_text()) if any(m['tag']=='SOURCE' for m in l['media'])}
rounds=0
while True:
    rounds+=1
    # The introduction was uploaded under a descriptive name; exclude its local numeric alias.
    cmd=['rclone','copy',str(ROOT/'media/videos'),'gdrive:','--drive-root-folder-id',FOLDER,'--filter','- /8005576.mp4','--filter','+ *.mp4','--filter','- *','--transfers','6','--checkers','8','--checksum','--drive-chunk-size','32M','--retries','3','--low-level-retries','5','--stats','30s','--stats-one-line','--log-level','INFO']
    result=subprocess.run(cmd)
    print('UPLOAD ROUND',rounds,'exit',result.returncode,flush=True)
    listing=subprocess.run(['rclone','lsjson','gdrive:','--drive-root-folder-id',FOLDER,'--max-depth','1','--hash'],capture_output=True,text=True)
    if listing.returncode==0:
        files=json.loads(listing.stdout)
        (ROOT/'manifests/drive-rclone.json').write_text(json.dumps(files,indent=2,ensure_ascii=False))
        videos=[f for f in files if f.get('MimeType')=='video/mp4']
        remote_ids={f['Name'].split('-')[0].split('.')[0] for f in videos}
        if expected <= remote_ids:
            print('UPLOAD COMPLETE',len(videos),flush=True);break
    dl=ROOT/'manifests/downloads.json'
    if dl.exists():
        try: records=json.loads(dl.read_text())
        except json.JSONDecodeError: records=[]
        if len(records)==86 and any(d['status'] in ('failed','insufficient_disk') for d in records):
            print('Downloads have failures; review before retrying.',flush=True);break
    time.sleep(10)
