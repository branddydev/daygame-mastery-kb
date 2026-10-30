"""Search the local KB without API calls: python3 scripts/search.py 'primera impresion' --limit 5"""
import argparse,json,pathlib,re,sqlite3
p=argparse.ArgumentParser();p.add_argument('query');p.add_argument('--limit',type=int,default=5);args=p.parse_args()
terms=re.findall(r'\w+',args.query,flags=re.UNICODE)
if not terms:raise SystemExit('La consulta no contiene palabras.')
q=' OR '.join('"'+t+'"' for t in terms)
db=sqlite3.connect(pathlib.Path(__file__).resolve().parents[1]/'rag/search.sqlite')
rows=db.execute('SELECT payload FROM chunks WHERE chunks MATCH ? ORDER BY bm25(chunks,0,3,1,1,0) LIMIT ?',(q,max(1,min(args.limit,50)))).fetchall()
print(json.dumps([json.loads(r[0]) for r in rows],ensure_ascii=False,indent=2))
