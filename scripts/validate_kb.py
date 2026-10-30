"""Validate provenance, retrieval coverage and published video sizes."""
import argparse,collections,json,pathlib,sys
p=argparse.ArgumentParser();p.add_argument('--require-complete',action='store_true');args=p.parse_args()
ROOT=pathlib.Path(__file__).resolve().parents[1]
cat=json.loads((ROOT/'manifests/catalog.json').read_text());status=json.loads((ROOT/'manifests/status.json').read_text());drive=json.loads((ROOT/'manifests/drive.json').read_text())
chunks=[json.loads(line) for line in (ROOT/'rag/chunks.jsonl').read_text().splitlines()]
errors=[]
def check(condition,message):
 if not condition:errors.append(message)
check(len(cat)==86,'Expected 86 mapped lessons');check(len({x['id'] for x in cat})==86,'Duplicate lesson IDs');check(len({x['chunk_id'] for x in chunks})==len(chunks),'Duplicate chunk IDs')
bylesson=collections.defaultdict(list)
for c in chunks:
 bylesson[c['id']].append(c);check(bool(c['text'].strip()),f'Empty chunk {c["chunk_id"]}');check(c['source_url'].startswith('https://cursos.juegatujuego.com/products/daygame-mastery/'),f'Invalid source {c["chunk_id"]}')
for l in cat:
 ident=l['id']
 if l['transcribed']:
  data=json.loads((ROOT/l['transcript_path']).read_text());segs=data['segments'];check(bool(data['text'].strip()),f'Empty transcript {ident}')
  coverage=set(i for c in bylesson[ident] for i in c.get('segment_ids',[]));check(coverage==set(s['id'] for s in segs),f'Segment coverage mismatch {ident}')
  previous=-1
  for s in segs:
   check(0<=s['start']<=s['end']<=data['duration']+2,f'Out of bounds timestamp {ident}:{s["id"]}');check(s['start']>=previous,f'Nonmonotonic timestamp {ident}:{s["id"]}');previous=s['start']
  raw_text=[]
  for part in data['provenance']['parts']:
   f=ROOT/part['path'];check(f.exists(),f'Missing raw response {part["path"]}')
   if f.exists():raw_text.append(json.loads(f.read_text())['text'].strip())
  check('\n'.join(raw_text)==data['text'],f'Aggregate differs from original text {ident}')
 if ident in drive['files'] and l['type']=='video':
  f=ROOT/'media/videos'/f'{ident}.mp4';meta=drive['files'][ident];check(meta.get('verified',False),f'Drive unverified {ident}')
  if f.exists() and meta.get('size') is not None:check(f.stat().st_size==int(meta['size']),f'Drive size mismatch {ident}')
if args.require_complete:check(status['complete'],'Ingestion is incomplete')
result={'ok':not errors,'lessons':len(cat),'chunks':len(chunks),'errors':errors,'complete':status['complete']}
(ROOT/'manifests/validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False));sys.exit(bool(errors))
