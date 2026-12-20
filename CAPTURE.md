# Capture only what you choose

The original `capture` command stores bookmarks, summaries and reviewed local files. The optional `collect` adapters extract source text. Run from the installed workspace. Preview first and repeat with `--apply` to create a project inbox note. Both invocations perform the extraction. A changing URL may return different content. To keep the exact reviewed version, save a trusted local text extract and use `capture` instead.

## Local examples

```sh
python brain.py collect document "notes.docx" --project Atlas
python brain.py collect slides "talk.pptx" --project Atlas
python brain.py collect chat "reviewed.json" --project Atlas
python brain.py collect image "screen.png" --language eng --project Atlas
python brain.py collect audio "podcast.mp3" --checkpoint "models/base.pt" --project Atlas
python brain.py collect audio "talk.mp4" --checkpoint "models/base.pt" --project Atlas
```

- Documents use the [existing inbox formats](DAILY.md). PDF text needs optional pypdf. Use selected pages or small text extracts for large books. PPTX reads slide XML text, up to 200 slide files and 128 MiB compressed. Slide file numbers can differ from presentation order.
- Chat reads a reviewed JSON array, or a messages array inside an object. Example: `[{"role":"user","content":"Remember the field trip."}]`. Only user and assistant strings are included. Never ingest a full account archive.
- Images require [Tesseract](https://tesseract-ocr.github.io/tessdoc/Command-Line-Usage.html) and the requested language data installed independently.
- Local audio, podcasts and videos require [Whisper](https://github.com/openai/whisper) and FFmpeg on PATH, plus a trusted existing .pt checkpoint. Use only media you are authorized to process. The adapter reads the resulting VTT including timestamps. It never selects a model to download. A long recording can exceed the 30-minute command timeout or the 4 MiB text limit.

## Network requests are explicit

```sh
python brain.py collect article "https://example.org/" --project Atlas --online
python brain.py collect github "https://github.com/OWNER/REPO" --project Atlas --online
python brain.py collect youtube "https://www.youtube.com/watch?v=VIDEO_ID" --project Atlas --language en --online
```

Replace placeholders with public sources. Article fetches a public HTTPS page without redirects or JavaScript. GitHub requests the public repository README from the GitHub API. Neither option clones or runs code. Use the final public URL without private parameters. The network provider sees the request.

YouTube requires [yt-dlp](https://github.com/yt-dlp/yt-dlp#subtitle-options) on PATH. One public video, one subtitle language, no account cookies or video download. If captions are unavailable, supply authorized local media to the audio adapter. No scraping around access restrictions. For screenshots, slides and transcripts, inspect the extraction and manually check important numbers and names. The detector for likely credentials can reject ordinary long strings or miss sensitive text.

Use [Chrome and phone capture](CONNECTORS.md) for a separate review inbox. Nothing arriving there becomes assistant context until you import it.
