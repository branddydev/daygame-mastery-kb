"""Transcribe completed downloads; retain verbatim API responses and timestamped aggregates."""
import concurrent.futures, json, math, os, pathlib, subprocess, time
import requests
ROOT=pathlib.Path(__file__).resolve().parents[1]
KEY=pathlib.Path(os.environ['APIMART_KEY_FILE']).read_text().strip()
URL='https://api.apimart.ai/v1/audio/transcriptions'
LESSONS=json.loads((ROOT/'sources/lesson-details.json').read_text())
IDS=[l['url'].split('/')[-1] for l in LESSONS if any(m['tag']=='SOURCE' for m in l['media'])]

def transcribe(ident):
    dest=ROOT/'transcripts/original'/ident
    dest.mkdir(exist_ok=True)
    final=ROOT/'transcripts/original'/f'{ident}.json'
    if final.exists(): return ident,'exists'
    video=ROOT/'media/videos'/f'{ident}.mp4'
    duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(video)]))
    combined=[]; texts=[]; parts=[]
    offsets=list(range(0,math.ceil(duration),900))
    if len(offsets)>1 and duration-offsets[-1]<2: offsets.pop()
    for n,offset in enumerate(offsets):
        chunk_seconds=(offsets[n+1] if n+1<len(offsets) else duration)-offset
        raw=dest/f'part-{n:03}.json'
        if raw.exists(): data=json.loads(raw.read_text())
        else:
            audio=ROOT/'media'/f'{ident}-{n:03}.mp3'
            subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-ss',str(offset),'-i',str(video),'-t',str(chunk_seconds),'-vn','-ac','1','-ar','16000','-b:a','48k',str(audio)],check=True)
            for attempt in range(3):
                with audio.open('rb') as f:
                    r=requests.post(URL,headers={'Authorization':'Bearer '+KEY},files={'file':(audio.name,f,'audio/mpeg')},data={'model':'whisper-1','language':'es','response_format':'verbose_json'},timeout=(30,600))
                if r.ok: break
                if r.status_code not in (429,500,502,503,504): r.raise_for_status()
                time.sleep(5*(attempt+1))
            r.raise_for_status()
            data=r.json()
            if not isinstance(data.get('text'),str) or not isinstance(data.get('segments'),list): raise ValueError('Invalid transcription response')
            raw.write_bytes(r.content)
        parts.append({'path':str(raw.relative_to(ROOT)),'offset_seconds':offset})
        texts.append(data['text'].strip())
        for seg in data['segments']:
            seg=dict(seg); seg['start']+=offset; seg['end']+=offset; seg['id']=len(combined); combined.append(seg)
    payload={'text':'\n'.join(texts),'segments':combined,'duration':duration,'language':'es','provenance':{'provider':'APIMart','model':'whisper-1','endpoint':URL,'human_verified':False,'parts':parts}}
    tmp=final.with_suffix('.tmp');tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2));tmp.replace(final)
    final.with_suffix('.txt').write_text(payload['text']+'\n')
    return ident,'done'

submitted=set(); errors=[]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    pending={}
    while len(submitted)<len(IDS) or pending:
        for ident in IDS:
            if ident not in submitted and (ROOT/'media/videos'/f'{ident}.mp4').exists():
                pending[pool.submit(transcribe,ident)]=ident;submitted.add(ident)
        for fut in list(pending):
            if fut.done():
                ident=pending.pop(fut)
                try: print(fut.result(),flush=True)
                except Exception as e:
                    errors.append({'id':ident,'error':str(e).replace(KEY,'[REDACTED]')});print(ident,'FAILED',type(e).__name__,flush=True)
                (ROOT/'manifests/transcription-errors.json').write_text(json.dumps(errors,indent=2))
        downloads=ROOT/'manifests/downloads.json'
        if downloads.exists():
            try: dl=json.loads(downloads.read_text())
            except json.JSONDecodeError: dl=[]
            if len(dl)==len(LESSONS):
                for entry in dl:
                    if entry['status'] in ('failed','insufficient_disk'):
                        submitted.add(entry['id'])
        if len(submitted)<len(IDS) or pending: time.sleep(5)
print('Complete',len(submitted),'errors',len(errors),flush=True)
