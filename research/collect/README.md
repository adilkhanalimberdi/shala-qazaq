# Collecting comments

## YouTube

Uses the official YouTube Data API. No login and no page scraping.

### One time: get a key

1. Open <https://console.cloud.google.com>, make a project.
2. "APIs & Services" → "Library" → "YouTube Data API v3" → "Enable".
3. "APIs & Services" → "Credentials" → "Create credentials" → "API key".
4. Restrict the key to "YouTube Data API v3".
5. Copy `research/collect/.env.example` to `research/collect/.env` and put the key there.
   This file is not in git. Never send the key in a chat.

### Run

From the repo root:

```bash
uv run --project packages/qazaq_nlp --env-file research/collect/.env python research/collect/youtube.py "https://youtu.be/VIDEO_ID"
```

Many videos: put one link per line in `data/collected/videos.txt` and add
`--file data/collected/videos.txt`.

After a stop (quota, network), add `--skip-collected` to fetch only the videos that are missing.

The result is `data/collected/youtube.csv`, with the columns of `corpus.csv`.

### What is removed

- Author names are never stored. User, video and comment ids are keyed hashes; the key is in
  `data/collected/salt`.
- Links, e-mails, phone numbers and @mentions become `<URL>`, `<EMAIL>`, `<PHONE>`, `<USER>`.
- Personal names inside a text are hidden, with their endings, when listed in
  `data/collected/names.txt` (one per line). The list is private.

The cleaning follows the team's parsing notebook: the same text twice from one author is kept
once, copied texts of 8 words or more are kept once, texts over 40 words are dropped. Unlike the
notebook, comments with no Cyrillic letters are dropped too.

Typos and slang are not touched.

### Rules

- The default quota is 10 000 units a day. One request costs 1 unit and returns up to 100
  comments.
- YouTube's API terms limit how long collected data may be stored without refreshing it
  (30 days). Mention the collection date in the paper.
- The file is not part of the splits yet. It may only be added to train.
