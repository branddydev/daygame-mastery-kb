"""Publish the complete-state README only after coverage and integrity checks pass."""
import collections,datetime,json,pathlib
R=pathlib.Path(__file__).resolve().parents[1]
s=json.loads((R/'manifests/status.json').read_text());v=json.loads((R/'manifests/validation.json').read_text());h=json.loads((R/'manifests/checksums.json').read_text())
assert s['complete'] and v['ok'] and v['complete'] and not h['errors']
assert sum('drive_id' in f and f['matches_drive'] for f in h['files'])==86
minutes=round(s['total_video_hours']*60)
providers=collections.Counter(json.loads(p.read_text())['provenance']['provider'] for p in (R/'transcripts/original').glob('*.json'))
text=f'''# Daygame Mastery — Biblioteca de conocimiento

Archivo privado del curso de Álvaro Reyes, preparado para consulta por IA con referencias verificables.

**Ingesta completa: 86 lecciones — 85 vídeos y una guía PDF de 7 páginas.** El archivo audiovisual suma aproximadamente {minutes//60} h {minutes%60:02} min, en 720p, y {s['expected_video_bytes']/1024**3:.2f} GiB. El índice contiene **{s['chunks']} fragmentos** para recuperación.

- [Mapa completo del curso](COURSE_MAP.md)
- [Vídeos y guía en Google Drive](https://drive.google.com/drive/folders/1zWYFccVMVVDuw8dy5agHRiSKB7MUB2SP)
- [Curso original](https://cursos.juegatujuego.com/products/daygame-mastery)
- [Instrucciones para agentes](AGENTS.md) y [guía de integración](USAGE.md)

## Empezar a consultar

Un agente debe leer `AGENTS.md` y `COURSE_MAP.md`, recuperar los pasajes relevantes y citar el título, minuto o página y enlace original. El repositorio y Drive son privados: cada IA o integración necesita acceso autorizado.

```sh
python3 scripts/search.py 'miedo al rechazo' --limit 5
```

La búsqueda local utiliza SQLite FTS5 y no consume APIs. Para integrar otro buscador o un sistema RAG, importar `rag/chunks.jsonl` con sus metadatos. Los embeddings dependen del sistema elegido y no están incluidos. `llms.txt` reúne los puntos de entrada.

## Contenido

| Ruta | Contenido |
|---|---|
| `sources/lesson-details.json` | Temario observado en Chrome, URLs originales y fuentes multimedia |
| `transcripts/original/<id>/part-*.json` | Respuestas originales de APIMart y resultados locales de Whisper, sin edición |
| `transcripts/original/<id>.json` y `.txt` | Transcripción unificada y desplazamientos de sus partes |
| `transcripts/<id>.srt` | Subtítulos derivados con tiempos ajustados a los límites del audio |
| `attachments/` y `sources/pdf-pages/` | PDF original y extracción por página |
| `knowledge/<id>.md` | Ficha y transcripción consultable de cada lección |
| `exports/course-sourcebook.md` | Fuentes procesadas reunidas en Markdown |
| `exports/modules/` | Fuentes separadas por los siete módulos del curso |
| `exports/drive-index.md` | Índice de títulos y enlaces para navegar el archivo de Drive |
| `rag/chunks.jsonl`, `rag/documents.jsonl` | Fragmentos y documentos para importar en sistemas de IA |
| `rag/search.sqlite` | Índice de búsqueda local |
| `manifests/` | Cobertura, enlaces de Drive, calidad automática y controles de integridad |
| `scripts/` | Descarga, transcripción, indexación y validación reproducibles |

Los vídeos binarios están en Drive y en `media/videos/` de la copia local; se excluyen de Git. Cada archivo conserva el ID original de su lección. El mapa relaciona ese ID con el título y los enlaces.

## Verificación y límites

Se verificaron las 86 lecciones, los tamaños de los vídeos frente a los metadatos de origen, la cobertura de segmentos en el índice y la coincidencia de los archivos de Drive con los locales mediante hashes. Los detalles están en `manifests/status.json`, `manifests/validation.json` y `manifests/checksums.json`.

**{providers.get('APIMart',0)} vídeos** se transcribieron íntegramente con **Whisper-1 a través de APIMart**. **{providers.get('APIMart + local MLX',0)} vídeos** se completaron con **Whisper large-v3-turbo local (MLX)** después de que APIMart devolviera HTTP 402; se reutilizaron las partes de APIMart que ya estaban completas. La procedencia de cada parte queda registrada en sus metadatos. No son transcripciones oficiales del instructor ni una revisión humana exhaustiva. No incluyen diarización ni toda la información visual: consultar el vídeo cuando importen el hablante, los gestos o las imágenes.

Las respuestas originales se conservan completas. Las fichas, los SRT y el índice ajustan los tiempos a los límites de cada parte de audio y excluyen segmentos fuera de esos límites o colas silenciosas con señales fuertes de alucinación. Las exclusiones y los segmentos de baja confianza quedan documentados en `manifests/quality.json` y en los metadatos de los fragmentos.

## Procedencia y permisos

El usuario confirmó el 30 de octubre de 2026 que tiene autorización del titular para descargar el curso, almacenar sus vídeos y transcripciones en Drive/GitHub y usarlos como base de conocimiento para IA. Esta declaración no concede una licencia pública ni redistribución a terceros desde este repositorio. Los contenidos mantienen los derechos de sus titulares.

Las credenciales se gestionan fuera del repositorio. Para repetir el procesamiento, consultar `USAGE.md`, `requirements.txt` y `.env.example`.
'''
(R/'README.md').write_text(text)
print('Complete-state README written.')
