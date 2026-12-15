# Public demo

A copy of the playground page that anyone can open. It runs the keyboard built from public text
only (`--public`), so no chat, survey answer or model made from them leaves the team.

## What it is

| | Full model (local) | Public model |
|---|---|---|
| Learns from | team chats and public text | public text only |
| Dev words right after autocorrect | 94.5% | 89.6% |
| Dev top-1 / top-3 | 93.6% / 97.0% | 86.8% / 91.9% |
| Correct words broken | 2.2% | 2.2% |
| Typos at top-1 | 80.9% | 58.8% |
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

It needs about 1.8 GB of memory.

## Put it online (Hugging Face Spaces)

Not done yet: it needs an account decision and publishes the page.

1. On huggingface.co create a Space: SDK Docker, public.
2. Upload the content of `dist/public-space` to it (the web page, or `hf upload`).
3. The Space builds the image and serves the page on `https://<name>-<user>.hf.space`.

The server only answers to its own host names (`--allow-host .hf.space`) and logs no text.

## Before sharing the link widely

- It has no rate limit. A free Space is fine for a defense, not for heavy traffic.
- The texts are CC BY: the README credits the Leipzig Corpora Collection. Keep it.
- The page itself says nothing about being a demo model. Add a line if it goes on a landing page.
