"""Complete missing parts locally, preserving successful APIMart responses unchanged."""
import json,math,pathlib,subprocess,time
import mlx_whisper
ROOT=pathlib.Path(__file__).resolve().parents[1]
MODEL='mlx-community/whisper-large-v3-turbo'
lessons=json.loads((ROOT/'sources/lesson-details.json').read_text())
results=[]
def encode_extra(value):
 if hasattr(value,'item'):return value.item()
 if hasattr(value,'tolist'):return value.tolist()
 raise TypeError(type(value).__name__)
for lesson in lessons:
 ident=lesson['url'].split('/')[-1];video=ROOT/'media/videos'/f'{ident}.mp4';final=ROOT/'transcripts/original'/f'{ident}.json'
 if not video.exists() or final.exists():continue
 duration=float(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','default=nw=1:nk=1',str(video)]))
 dest=ROOT/'transcripts/original'/ident;dest.mkdir(exist_ok=True)
 offsets=list(range(0,math.ceil(duration),900));parts=[];segments=[];texts=[]
 for n,offset in enumerate(offsets):
  api=dest/f'part-{n:03}.json';local=dest/f'part-{n:03}.local.json'
  if api.exists():
   raw=api;data=json.loads(raw.read_text());provider='APIMart';model='whisper-1'
  else:
   raw=local;provider='local MLX';model=MODEL
   if local.exists():data=json.loads(local.read_text())
   else:
    audio=ROOT/'media'/f'{ident}-{n:03}.mp3'
    if not audio.exists():subprocess.run(['ffmpeg','-nostdin','-hide_banner','-loglevel','error','-y','-ss',str(offset),'-i',str(video),'-t',str(min(900,duration-offset)),'-vn','-ac','1','-ar','16000','-b:a','48k',str(audio)],check=True)
    print('Local part',ident,n,'start',flush=True);start=time.time()
    data=mlx_whisper.transcribe(str(audio),path_or_hf_repo=MODEL,language='es',verbose=False,condition_on_previous_text=False)
    temp=local.with_suffix('.tmp');temp.write_text(json.dumps(data,ensure_ascii=False,indent=2,default=encode_extra));temp.replace(local)
    print('Local part',ident,n,'done',round(time.time()-start,1),'seconds',flush=True)
  texts.append(data['text'].strip())
  parts.append({'path':str(raw.relative_to(ROOT)),'offset_seconds':offset,'provider':provider,'model':model})
  for segment in data['segments']:
   segment=dict(segment);segment['start']+=offset;segment['end']+=offset;segment['id']=len(segments);segments.append(segment)
 payload={'text':'\n'.join(texts),'segments':segments,'duration':duration,'language':'es','provenance':{'provider':'APIMart + local MLX','model':'whisper-1 / whisper-large-v3-turbo','human_verified':False,'fallback_reason':'APIMart HTTP 402 payment required','parts':parts}}
 tmp=final.with_suffix('.tmp');tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2,default=encode_extra));tmp.replace(final);final.with_suffix('.txt').write_text(payload['text']+'\n')
 results.append({'id':ident,'status':'complete','reason':'APIMart HTTP 402','local_parts':sum(p['provider']=='local MLX' for p in parts),'api_parts_reused':sum(p['provider']=='APIMart' for p in parts)})
 (ROOT/'manifests/local-fallbacks.json').write_text(json.dumps(results,indent=2))
 print('Completed fallback',ident,flush=True)
print('Local fallback complete',flush=True)
