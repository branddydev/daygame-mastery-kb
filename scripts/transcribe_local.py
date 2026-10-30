import json, pathlib, sys, time
import mlx_whisper
ROOT = pathlib.Path(__file__).resolve().parents[1]
MODEL = 'mlx-community/whisper-large-v3-turbo'
paths = [pathlib.Path(p) for p in sys.argv[1:]] or sorted((ROOT/'media/videos').glob('*.mp4'))
for p in paths:
    out = ROOT/'transcripts/original'/p.stem
    if out.with_suffix('.json').exists():
        continue
    started = time.time()
    print(f'Transcribing {p.name}', flush=True)
    result = mlx_whisper.transcribe(str(p), path_or_hf_repo=MODEL, language='es', verbose=False, condition_on_previous_text=False)
    result['provenance'] = {'engine':'mlx-whisper','model':MODEL,'source_file':str(p.relative_to(ROOT)), 'language_hint':'es','human_verified':False}
    out.with_suffix('.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    out.with_suffix('.txt').write_text(result['text'].strip()+'\n')
    print(f'Done {p.name}: {len(result["segments"])} segments, {time.time()-started:.1f}s', flush=True)
