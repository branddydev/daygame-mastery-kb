import concurrent.futures,json,pathlib,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]
lessons=json.loads((ROOT/'sources/lesson-details.json').read_text())
def read(l):
 ident=l['url'].split('/')[-1];urls=[m['src'] for m in l['media'] if m['tag']=='SOURCE']
 if not urls:return None
 f=ROOT/'media/videos'/f'{ident}.info.json'
 if f.exists():d=json.loads(f.read_text())
 else:
  r=subprocess.run(['yt-dlp','--no-update','--skip-download','--dump-single-json','-f','best[height<=720]/best',urls[0]],capture_output=True,text=True)
  if r.returncode:return {'id':ident,'error':r.stderr[-500:]}
  d=json.loads(r.stdout)
 return {'id':ident,'source_url':l['url'],'media_url':urls[0],'media_id':d.get('id'),'duration_seconds':d.get('duration'),'width':d.get('width'),'height':d.get('height'),'size_bytes':d.get('filesize'),'format_id':d.get('format_id'),'subtitles_available':list(d.get('subtitles',{}))}
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
 results=[r for r in pool.map(read,lessons) if r]
(ROOT/'manifests/media-metadata.json').write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print(json.dumps({'videos':len(results),'hours':sum(r.get('duration_seconds') or 0 for r in results)/3600,'GiB':sum(r.get('size_bytes') or 0 for r in results)/1024**3,'errors':sum('error' in r for r in results)}))
