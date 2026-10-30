"""Build citeable Markdown, JSONL retrieval chunks, SQLite FTS and coverage manifests."""
import collections, datetime, hashlib, json, pathlib, re, sqlite3, unicodedata
ROOT=pathlib.Path(__file__).resolve().parents[1]
def dump(path,obj):
    p=ROOT/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def stamp(seconds):
    s=int(seconds);return f'{s//3600:02}:{s//60%60:02}:{s%60:02}'
def srt_time(seconds):
    ms=round(seconds*1000);return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'
def normalize_segments(data):
    bounds={};cursor=0;parts=data['provenance']['parts']
    for n,part in enumerate(parts):
        raw=json.loads((ROOT/part['path']).read_text())
        low=part['offset_seconds'];high=parts[n+1]['offset_seconds'] if n+1<len(parts) else data['duration']
        for _ in raw['segments']:bounds[cursor]=(low,high);cursor+=1
    result=[];excluded={};adjusted=[]
    for seg in data['segments']:
        low,high=bounds[seg['id']]
        if seg['start']>=high:
            excluded[seg['id']]='timestamp_outside_audio_part';continue
        if seg['start']>=high-.5 and seg.get('no_speech_prob',0)>.9:
            excluded[seg['id']]='probable_hallucination_in_silent_tail';continue
        normalized={**seg,'start':max(low,min(seg['start'],high)),'end':max(low,min(seg['end'],high))}
        if normalized['start']!=seg['start'] or normalized['end']!=seg['end']:adjusted.append(seg['id'])
        result.append(normalized)
    return result,excluded,adjusted
lessons=json.loads((ROOT/'sources/lesson-details.json').read_text())
module_order=list(dict.fromkeys(l.get('module','') for l in lessons))
lessons.sort(key=lambda l:module_order.index(l.get('module','')))
drive=json.loads((ROOT/'manifests/drive.json').read_text())
metadata={m['id']:m for m in json.loads((ROOT/'manifests/media-metadata.json').read_text())} if (ROOT/'manifests/media-metadata.json').exists() else {}
chunks=[];catalog=[];quality=[]
for order,l in enumerate(lessons,1):
    ident=l['url'].split('/')[-1];module=l.get('module','');video=ROOT/'media/videos'/f'{ident}.mp4';transcript=ROOT/'transcripts/original'/f'{ident}.json'
    item={'id':ident,'order':order,'title':l['title'],'module':module,'source_url':l['url'],'drive_url':drive['files'].get(ident,{}).get('url'),'type':'video' if any(m['tag']=='SOURCE' for m in l['media']) else 'pdf','downloaded':video.exists() if any(m['tag']=='SOURCE' for m in l['media']) else (ROOT/'attachments/daygame-domination-implementacion.pdf').exists(),'transcribed':transcript.exists(),'human_verified':False}
    if ident in metadata:item.update(duration_seconds=metadata[ident].get('duration_seconds'),expected_size_bytes=metadata[ident].get('size_bytes'),video_height=metadata[ident].get('height'))
    body=[f'# {l["title"]}',f'Módulo: {module}',f'Fuente: {l["url"]}']
    if item['drive_url']:body.append(f'Archivo en Drive: {item["drive_url"]}')
    body.append('Esta ficha reproduce texto extraído de la fuente; no es un resumen interpretativo.')
    base={k:item[k] for k in ['id','title','module','source_url','drive_url','type']}
    if transcript.exists():
        data=json.loads(transcript.read_text());base.update(transcription_provider=data['provenance']['provider'],transcription_model=data['provenance']['model']);item.update(transcription_provider=data['provenance']['provider'],transcription_model=data['provenance']['model']);raw_segs=data['segments'];segs,excluded_reasons,adjusted=normalize_segments(data);excluded=list(excluded_reasons);item['excluded_segment_ids']=excluded;item['duration_seconds']=data['duration'];item['word_count']=len(data['text'].split());item['transcript_path']=str(transcript.relative_to(ROOT));item['status']='transcribed'
        if excluded:body.append(f'Segmentos fuera de los límites del audio o de cola silenciosa excluidos del índice: {excluded}. Se conservan íntegros en la fuente original.')
        body.extend([f'Transcripción automática: {data["provenance"]["model"]} vía {data["provenance"].get("provider","local")}. Sin revisión humana.',f'Fuente sin editar: [JSON](../{item["transcript_path"]}) · [TXT](../transcripts/original/{ident}.txt)','\n## Transcripción con marcas de tiempo'])
        (ROOT/'transcripts'/f'{ident}.srt').write_text('\n\n'.join(f'{i+1}\n{srt_time(s["start"])} --> {srt_time(s["end"])}\n{s["text"].strip()}' for i,s in enumerate(segs))+'\n')
        for s in segs:body.append(f'**[{stamp(s["start"])}–{stamp(s["end"])}]** {s["text"].strip()}')
        start=0;n=0
        while start<len(segs):
            end=start;words=0
            while end<len(segs) and (words<350 or end==start):words+=len(segs[end]['text'].split());end+=1
            ss=segs[start:end];n+=1
            chunks.append({**base,'chunk_id':f'{ident}-t{n:04}','text':' '.join(s['text'].strip() for s in ss),'start_seconds':ss[0]['start'],'end_seconds':ss[-1]['end'],'segment_ids':[s['id'] for s in ss],'transcript_path':item['transcript_path'],'citation':f'{l["title"]}, {stamp(ss[0]["start"])}–{stamp(ss[-1]["end"])}','human_verified':False,'flagged_segment_ids':[s['id'] for s in ss if s.get('no_speech_prob',0)>.8 or s.get('avg_logprob',0)<-1],'timestamps_adjusted':any(s['id'] in adjusted for s in ss)})
            if end==len(segs):break
            start=max(start+1,end-1)
        flags=[s['id'] for s in segs if s.get('no_speech_prob',0)>.8 or s.get('avg_logprob',0)<-1]
        quality.append({'lesson_id':ident,'segments':len(segs),'flagged_segment_ids':flags,'last_segment_end':segs[-1]['end'] if segs else None,'duration_seconds':data['duration'],'review_status':'automatic_only','excluded_segment_reasons':excluded_reasons,'timestamp_clamped_segment_ids':adjusted})
    elif item['type']=='pdf' and (ROOT/'sources/daygame-domination-implementacion.txt').exists():
        pages=(ROOT/'sources/daygame-domination-implementacion.txt').read_text().split('\f')
        if not pages[-1].strip():pages.pop()
        item.update(status='text_extracted',pages=len(pages),text_path='sources/daygame-domination-implementacion.txt')
        body.append('\n## Texto extraído por página')
        for page,text in enumerate(pages,1):
            (ROOT/'sources/pdf-pages'/f'{ident}-p{page:02}.txt').write_text(text)
            body.append(f'\n### Página {page}\n\n{text.strip()}')
            words=text.split()
            for n,start in enumerate(range(0,len(words),320),1):
                chunks.append({**base,'chunk_id':f'{ident}-p{page:02}-{n:02}','text':' '.join(words[start:start+350]),'page':page,'text_path':item['text_path'],'citation':f'{l["title"]}, página {page}','human_verified':False})
    else:item['status']='pending';body.append('Contenido pendiente de procesar. No inferir el contenido a partir del título.')
    (ROOT/'knowledge'/f'{ident}.md').write_text('\n\n'.join(body)+'\n');catalog.append(item)
(ROOT/'rag/chunks.jsonl').write_text(''.join(json.dumps(c,ensure_ascii=False)+'\n' for c in chunks))
(ROOT/'rag/chunks.schema.json').write_text(json.dumps({'$schema':'https://json-schema.org/draft/2020-12/schema','type':'object','required':['chunk_id','id','title','module','source_url','type','text','citation','human_verified'],'properties':{'chunk_id':{'type':'string'},'id':{'type':'string'},'type':{'enum':['video','pdf']},'text':{'type':'string','minLength':1},'source_url':{'type':'string','format':'uri'},'drive_url':{'type':['string','null']},'start_seconds':{'type':'number','minimum':0},'end_seconds':{'type':'number','minimum':0},'page':{'type':'integer','minimum':1},'segment_ids':{'type':'array','items':{'type':'integer'}},'human_verified':{'type':'boolean'}}},indent=2)+'\n')
db=sqlite3.connect(ROOT/'rag/search.sqlite');db.execute('DROP TABLE IF EXISTS chunks');db.execute("CREATE VIRTUAL TABLE chunks USING fts5(chunk_id UNINDEXED,title,module,text,payload UNINDEXED,tokenize='unicode61 remove_diacritics 2')")
db.executemany('INSERT INTO chunks VALUES (?,?,?,?,?)',[(c['chunk_id'],c['title'],c['module'],c['text'],json.dumps(c,ensure_ascii=False)) for c in chunks]);db.commit();db.close()
dump('manifests/catalog.json',catalog);dump('manifests/quality.json',quality)
status={'updated_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'lessons_expected':86,'lessons_mapped':len(catalog),'videos_expected':85,'videos_downloaded':sum(x['downloaded'] for x in catalog if x['type']=='video'),'videos_transcribed':sum(x['transcribed'] for x in catalog),'videos_in_drive':sum(x['id'] in drive['files'] for x in catalog if x['type']=='video'),'pdf_extracted':any(x.get('status')=='text_extracted' for x in catalog),'chunks':len(chunks),'total_video_hours':sum(x.get('duration_seconds') or 0 for x in metadata.values())/3600,'expected_video_bytes':sum(x.get('size_bytes') or 0 for x in metadata.values()),'complete':False}
status['complete']=status['videos_downloaded']==status['videos_transcribed']==status['videos_in_drive']==85 and status['pdf_extracted'] and len(catalog)==86
status['modules']=[{'name':m,'lessons':sum(x['module']==m for x in catalog),'videos_transcribed':sum(x['module']==m and x['transcribed'] for x in catalog)} for m in module_order]
dump('manifests/status.json',status)
lines=['# Mapa completo del curso','86 lecciones publicadas: 85 vídeos y una guía PDF. La numeración de las interacciones conserva los saltos de la plataforma.','']
for module in module_order:
    items=[x for x in catalog if x['module']==module];lines.extend([f'## {module} ({len(items)})','', '| # | Lección | Tipo | Texto | Drive |','|---|---|---|---|---|'])
    for x in items:lines.append(f'| {x["order"]} | [{x["title"]}]({x["source_url"]}) · [ficha](knowledge/{x["id"]}.md) | {x["type"]} | {x["status"]} | '+(f'[archivo]({x["drive_url"]})' if x['drive_url'] else 'pendiente')+' |')
    lines.append('')
(ROOT/'COURSE_MAP.md').write_text('\n'.join(lines)+'\n')
print(json.dumps(status,ensure_ascii=False))
# Portable sourcebooks for systems that ingest Markdown or whole documents.
exports=ROOT/'exports';(exports/'modules').mkdir(parents=True,exist_ok=True)
sourcebook=['# Daygame Mastery — Fuentes procesadas','Transcripciones automáticas y extracción PDF. Consultar AGENTS.md y manifests/status.json.']
documents=[]
for module in module_order:
    items=[x for x in catalog if x['module']==module and x['status']!='pending']
    blocks=[(ROOT/'knowledge'/f'{x["id"]}.md').read_text() for x in items]
    for x,block in zip(items,blocks):documents.append({**x,'text':block})
    slug=re.sub(r'[^a-z0-9]+','-',unicodedata.normalize('NFKD',module).encode('ascii','ignore').decode().lower()).strip('-')
    (exports/'modules'/f'{slug}.md').write_text('\n\n---\n\n'.join(b.replace('](../transcripts/','](../../transcripts/') for b in blocks)+'\n')
    sourcebook.extend(blocks)
(exports/'course-sourcebook.md').write_text('\n\n---\n\n'.join(sourcebook)+'\n')
(ROOT/'rag/documents.jsonl').write_text(''.join(json.dumps(d,ensure_ascii=False)+'\n' for d in documents))
(ROOT/'llms.txt').write_text('# Daygame Mastery\n\nBiblioteca privada del curso de Álvaro Reyes.\n\n- [Reglas de consulta](AGENTS.md)\n- [Mapa del curso](COURSE_MAP.md)\n- [Guía de integración](USAGE.md)\n- [Cobertura actual](manifests/status.json)\n- [Fragmentos para recuperación](rag/chunks.jsonl)\n- [Documentos por lección](rag/documents.jsonl)\n- [Fuentes unificadas](exports/course-sourcebook.md)\n')
# A human-readable index accompanies the video archive in Drive.
index=['# Daygame Mastery — Índice de vídeos y fuentes','',
       'Repositorio privado: https://github.com/branddydev/daygame-mastery-kb',
       'Curso original: https://cursos.juegatujuego.com/products/daygame-mastery','',
       'Los nombres numéricos de los vídeos son los IDs originales de las lecciones. Este índice relaciona cada archivo con su título y fuente. Las transcripciones son automáticas y se conservan en el repositorio.','',
       '| Módulo | Lección | Fuente original | Archivo en Drive | Transcripción/ficha |',
       '|---|---|---|---|---|']
for x in catalog:
    archived=f'[Ver archivo]({x["drive_url"]})' if x['drive_url'] else 'Pendiente de verificación'
    index.append(f'| {x["module"]} | {x["title"]} | [Abrir lección]({x["source_url"]}) | {archived} | [Leer ficha](https://github.com/branddydev/daygame-mastery-kb/blob/main/knowledge/{x["id"]}.md) |')
(exports/'drive-index.md').write_text('\n'.join(index)+'\n')
