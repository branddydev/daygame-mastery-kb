# Consultar la biblioteca con una IA

## Entrada recomendada

Dar acceso de lectura al repositorio privado y comenzar por `AGENTS.md`, `COURSE_MAP.md` y `manifests/status.json`. Un repositorio privado requiere autenticar a cada IA o integración; crear el repositorio no conecta automáticamente otros servicios.

Para una consulta puntual, buscar los pasajes relevantes y entregar al modelo el texto del fragmento junto con su `citation`, `source_url`, `drive_url` y marca de tiempo o página. Así puede responder con evidencia sin cargar todo el curso en cada conversación.

```sh
python3 scripts/search.py 'miedo al rechazo' --limit 5
```

La búsqueda incluida es léxica, con SQLite FTS5 y tolerancia a tildes. No usa APIs ni requiere una clave. El resultado es JSON con la procedencia de cada pasaje.

## Importación en un sistema RAG

`rag/chunks.jsonl` contiene un objeto por fragmento, de unas 350 palabras y solapamiento entre fragmentos. Para cada objeto:

1. Indexar el campo `text` como contenido; usar `chunk_id` como ID estable.
2. Conservar el resto de campos como metadatos. `id` identifica la lección, no el fragmento.
3. Si el sistema utiliza embeddings, generarlos con el modelo elegido para ese sistema. Este repositorio no presupone una dimensión ni incluye vectores.
4. Recuperar los fragmentos de la consulta y proporcionar al modelo texto y metadatos.
5. Exigir una respuesta con referencias. No citar un minuto ni una página ausentes del fragmento recuperado.

`knowledge/<id>.md` permite lectura directa de una lección. `exports/course-sourcebook.md` reúne el material procesado en un solo archivo, y `exports/modules/` lo separa por módulos. No asumir que todo el curso cabe en la ventana de contexto de cualquier modelo.

## Formato y procedencia

- `transcripts/original/<id>/part-000.json`: respuesta exacta de APIMart para una parte de audio.
- `transcripts/original/<id>.json`: texto unificado y segmentos con tiempos absolutos dentro del vídeo; `provenance.parts` registra cada desplazamiento.
- `transcripts/original/<id>.txt`: texto de la transcripción, sin resúmenes ni correcciones editoriales.
- `transcripts/<id>.srt`: subtítulos derivados de los mismos segmentos.
- `sources/pdf-pages/`: extracción de cada página del PDF.
- `manifests/quality.json`: segmentos que requieren revisión por señales automáticas de baja confianza. No representa una revisión humana exhaustiva.
- `manifests/drive.json`: enlaces de los archivos subidos y tamaños verificados.

## Reproducir el procesamiento

Se necesita Python 3, yt-dlp y ffmpeg. La descarga usa las fuentes que se observaron en una sesión autorizada de Chrome; pueden dejar de estar disponibles.

```sh
python3 scripts/download_videos.py
# requests se instala en el entorno Python; la clave se guarda fuera del repo.
APIMART_KEY_FILE=/ruta/privada/clave python3 scripts/transcribe_apimart.py
python3 scripts/build_kb.py
python3 scripts/validate_kb.py --require-complete
```

`transcribe_apimart.py` conserva las partes ya completadas y procesa vídeos descargados. La subida a Drive se realiza por el conector o por Chrome; no se automatiza mediante credenciales guardadas en el repo. Después de nuevas subidas, actualizar el manifiesto con metadatos verificados y reconstruir el índice.

## Prompt de consulta

> Responde a mi pregunta utilizando los fragmentos recuperados de Daygame Mastery. Distingue lo que afirma el instructor de tu interpretación. Incluye título, minuto o página y enlace original en cada afirmación central. Si las fuentes recuperadas no bastan, dilo y solicita otra búsqueda. Las transcripciones son automáticas: no inventes correcciones ni detalles visuales.
