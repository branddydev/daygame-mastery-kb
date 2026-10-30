import concurrent.futures, json, pathlib, subprocess, shutil
ROOT = pathlib.Path(__file__).resolve().parents[1]
lessons = json.loads((ROOT/'sources/lesson-details.json').read_text())
def download(lesson):
    ident = lesson['url'].rstrip('/').split('/')[-1]
    urls = [m['src'] for m in lesson['media'] if m['tag']=='SOURCE' and m.get('src','').startswith('https:')]
    if not urls: return {'id':ident,'status':'no_video'}
    if shutil.disk_usage(ROOT).free < 5*1024**3: return {'id':ident,'status':'insufficient_disk'}
    cmd = ['yt-dlp','--no-update','--no-playlist','--no-progress','--retries','3','--write-info-json','--write-subs','--all-subs','-f','best[height<=720]/best','-o',str(ROOT/'media/videos'/f'{ident}.%(ext)s'), urls[0]]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(f'{ident}: {r.returncode}', flush=True)
    return {'id':ident,'status':'downloaded' if r.returncode==0 else 'failed','log':(r.stdout+r.stderr).replace(str(ROOT),'$KB_ROOT')[-2000:]}
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    results = []
    for result in pool.map(download,lessons):
        results.append(result)
        (ROOT/'manifests/downloads.json').write_text(json.dumps(results,indent=2,ensure_ascii=False))
