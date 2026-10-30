"""Compare downloaded videos with Drive's hashes and record SHA-256 for all sources."""
import collections,hashlib,json,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
remote=json.loads((ROOT/'manifests/drive-rclone.json').read_text())
rows=[];errors=[]
expected={l['url'].split('/')[-1] for l in json.loads((ROOT/'sources/lesson-details.json').read_text()) if any(m['tag']=='SOURCE' for m in l['media'])}
remote_ids=[f['Name'].split('-')[0].split('.')[0] for f in remote if f.get('MimeType')=='video/mp4']
if set(remote_ids)!=expected:errors.append('Remote video IDs differ from expected: missing='+str(sorted(expected-set(remote_ids)))+', unexpected='+str(sorted(set(remote_ids)-expected)))
if len(remote_ids)!=len(set(remote_ids)):errors.append('Duplicate remote lesson IDs: '+str([i for i,n in collections.Counter(remote_ids).items() if n>1]))
for entry in remote:
 if entry.get('IsDir') or entry.get('MimeType') not in ('video/mp4','application/pdf'):continue
 name=entry['Name'];ident=name.split('-')[0].split('.')[0]
 path=ROOT/'media/videos'/f'{ident}.mp4' if entry.get('MimeType')=='video/mp4' else ROOT/'attachments'/name
 if not path.exists():errors.append(f'No local source for {name}');continue
 md5=hashlib.md5();sha=hashlib.sha256()
 with path.open('rb') as f:
  for block in iter(lambda:f.read(8*1024*1024),b''):md5.update(block);sha.update(block)
 ok=path.stat().st_size==entry['Size'] and md5.hexdigest()==entry.get('Hashes',{}).get('md5') and (not entry.get('Hashes',{}).get('sha256') or sha.hexdigest()==entry['Hashes']['sha256'])
 if not ok:errors.append(f'Hash or size mismatch: {name}')
 rows.append({'local_path':str(path.relative_to(ROOT)),'drive_id':entry['ID'],'bytes':path.stat().st_size,'md5':md5.hexdigest(),'sha256':sha.hexdigest(),'matches_drive':ok})
for path in sorted((ROOT/'transcripts/original').rglob('*')):
 if path.is_file() and path.suffix in ('.json','.txt'):
  rows.append({'local_path':str(path.relative_to(ROOT)),'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
(ROOT/'manifests/checksums.json').write_text(json.dumps({'files':rows,'errors':errors},ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'verified_remote_files':sum('drive_id' in x for x in rows),'sources_hashed':len(rows),'errors':errors}));sys.exit(bool(errors))
