# Public demo

A copy of the playground page that anyone can open. There are two builds:

- **shared** (`--shared`, the one to put online): public text plus the *common language* of the
  team's chats. Only words and word sequences (two or three words) found in at least 5 messages
  from at least 2 chats stay, names never do, and no message is shipped: the server loads one
  file of counts (`qazaq_nlp.share`, `qazaq_nlp.export`).
- **public** (`--public`): public text only, nothing from the chats.

Everything in a public Space can be downloaded by anyone, the model file too. That is why the
shared build keeps only what many messages from several chats use: a rare word or phrase from
one chat cannot be read out of it.

## What it is

| | Full model (local only) | Shared model | Public model |
|---|---|---|---|
| Learns from | chats and public text | common language of the chats, public text | public text |
| Dev words right after autocorrect | 82.4% | 81.8% | 81.2% |
| Dev top-1 / top-3 | 93.6% / 97.0% | 93.6% / 96.2% | 86.8% / 91.9% |
| Correct words broken (dev) | 1.1% | 1.1% | 0.0% |
| Next-word top-3 (dev) | 9.4% | 8.7% | weak |
| Keystrokes saved (dev) | 19.9% | 18.7% | weak |
| Memory of the server | 2.0 GB | 0.9 GB | 1.8 GB |

Numbers: `research/share/results.json` (full and shared, measured in one run),
`research/public/results.json`. The shared thresholds were picked on dev
(`keyboard.SHARED_THRESHOLDS`); the test was not run again.

## Build the folder

```bash
uv run --project packages/qazaq_nlp python apps/playground/build_public_bundle.py --shared
```

It needs the local `data/` folder (the chats are read here, on the team's computer) and writes
`dist/shared-space` (26 MB, gitignored): the page, the engine, the NLP package, the public data
files, `data/models/keyboard.json.gz` (21 MB of counts), a Dockerfile and a README for Hugging
Face Spaces. Without `--shared` it writes `dist/public-space` (9.5 MB) instead. Test it without
Docker:

```bash
cd dist/shared-space
PYTHONPATH=packages/qazaq_nlp/src python app/server.py --model data/models/keyboard.json.gz --data data --port 8766
```

Or test the exact image the Space will run (Docker Desktop):

```bash
cd dist/shared-space
docker build -t shala-qazaq-shared .
docker run --rm -p 7860:7860 shala-qazaq-shared
```

Then open http://127.0.0.1:7860. The image is about 230 MB and starts in about a minute. Checked
on 2026-12-16: `/api/health` says `"model": "shared"`, the about tab shows
its own numbers (no badge: visitors do not need to know which model runs), a foreign Host gets 404, a `*.hf.space` Host gets the page, `калай` becomes
`қалай`, `крч` stays with `короче` offered. The public build was checked the same way on
2026-12-15.

## Put it online (Hugging Face Spaces)

Checked on 2026-12-16: a Docker Space on the free CPU basic hardware now needs a PRO subscription,
and so does a "protected" Space (page open, files hidden). Without PRO the keyboard runs on the
team server instead: `docs/deployment.md`, section Keyboard. The steps below still work with PRO.

The owner does this step: it needs his account and publishes the page.

1. On huggingface.co: New Space. Name for example `shala-qazaq`, SDK **Docker**, template
   **Blank**, hardware **CPU basic** (free, 16 GB of memory, enough), visibility public.
2. Upload the content of `dist/shared-space` (not the folder itself, its content: `Dockerfile`,
   `README.md`, `app/`, `data/`, `packages/`). Either in the browser (Files, Add file, Upload
   files, drag everything in, Commit) or from the terminal:

   ```bash
   uvx --from huggingface_hub hf auth login
   uvx --from huggingface_hub hf upload <user>/shala-qazaq dist/shared-space . --repo-type space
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
