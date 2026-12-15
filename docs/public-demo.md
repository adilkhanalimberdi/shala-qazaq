# Public demo

A copy of the playground page that anyone can open. It runs the keyboard built from public text
only (`--public`), so no chat, survey answer or model made from them leaves the team.

## What it is

| | Full model (local) | Public model |
|---|---|---|
| Learns from | team chats and public text | public text only |
| Dev words right after autocorrect | 82.4% | 81.2% |
| Dev top-1 / top-3 | 93.6% / 97.0% | 86.8% / 91.9% |
| Correct words broken (dev) | 1.1% | 0.0% |
| Typos at top-1 (dev) | 80.9% | 58.8% |
| Next-word suggestions | from chats | from Wikipedia sentences, weak |

Numbers: `research/autocorrect/results.json`, `research/public/results.json`.

## Build the folder

```bash
uv run --project packages/qazaq_nlp python apps/playground/build_public_bundle.py
```

It writes `dist/public-space` (9.5 MB, gitignored): the page, the engine, the NLP package, the
public data files, a Dockerfile and a README for Hugging Face Spaces. Test it without Docker:

```bash
cd dist/public-space
PYTHONPATH=packages/qazaq_nlp/src python app/server.py --public --data data --port 8766
```

It needs about 1.8 GB of memory. Or test the exact image the Space will run (Docker Desktop):

```bash
cd dist/public-space
docker build -t shala-qazaq-public .
docker run --rm -p 7860:7860 shala-qazaq-public
```

Then open http://127.0.0.1:7860. The image is about 200 MB and starts in about a minute. Checked
on 2026-12-15: `/api/health` says `"public": true`, the page shows the "публичная модель" badge
and its own numbers, a foreign Host gets 404, a `*.hf.space` Host gets the page.

## Put it online (Hugging Face Spaces)

The owner does this step: it needs his account and publishes the page.

1. On huggingface.co: New Space. Name for example `shala-qazaq`, SDK **Docker**, template
   **Blank**, hardware **CPU basic** (free, 16 GB of memory, enough), visibility public.
2. Upload the content of `dist/public-space` (not the folder itself, its content: `Dockerfile`,
   `README.md`, `app/`, `data/`, `packages/`). Either in the browser (Files, Add file, Upload
   files, drag everything in, Commit) or from the terminal:

   ```bash
   uvx --from huggingface_hub hf auth login
   uvx --from huggingface_hub hf upload <user>/shala-qazaq dist/public-space . --repo-type space
   ```

3. The Space builds the image (a few minutes) and serves the page on
   `https://<user>-shala-qazaq.hf.space`. The first open after a long pause wakes it up: about a
   minute.
4. In the Chrome extension popup, put that address as the server and press "Проверить".

The server only answers to its own host names (`--allow-host .hf.space`) and logs no text. A free
Space sleeps after 48 hours without visitors: open it once before the defense.

## Before sharing the link widely

- It has no rate limit. A free Space is fine for a defense, not for heavy traffic.
- The texts are CC BY: the README credits the Leipzig Corpora Collection. Keep it.
