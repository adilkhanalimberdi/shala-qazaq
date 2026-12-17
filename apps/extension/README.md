# Browser extension (Chrome and Firefox)

The keyboard helper on any website: autocorrect on space (`калай → қалай`), and a small strip
of suggestions under the caret (fixes, word completions, next words). It is a thin client: the
models stay in Python and run in the playground server. The extension sends the text before the
caret and shows the answer.

Manifest V3, plain JavaScript, no build step, no dependencies. One code for Chrome and Firefox;
only the manifest differs, and `tools/pack.py` writes the Firefox one (see Firefox below).

## Load it

1. Open `chrome://extensions` and turn on **Developer mode**.
2. **Load unpacked** and pick the `apps/extension` folder.
3. A short guide opens in a new tab (only on the first install; later it is **How to use** in
   the popup).
4. Pin the extension and open its popup on the site where you want it.
5. Turn on **On this site** (**На этом сайте**). It is off on every site until you do this.

After you change the code, press the reload button on the extension card and reload the page.

In Firefox, build the Firefox copy first (`pack.py --unpacked`, see Publish), then open
`about:debugging#/runtime/this-firefox`, **Load Temporary Add-on…** and pick `manifest.json` in
`dist/shala-qazaq-extension-<version>-firefox`. A temporary add-on stays until Firefox restarts;
**Reload** on its card picks up a new build.

The popup and the guide speak Kazakh, Russian and English: the browser's language first, then
whatever the writer picks with **Қаз / Рус / Eng** at the bottom of the popup.

## Server

By default the extension talks to the team's server, https://shala.alimberdi.tech, which runs
the shared model (the chats' common language, `research/share`). The server settings sit under
**Advanced** in the popup; they open by themselves when the server does not answer.

To use the full model on this computer instead, start the local server, open **Advanced** and
type `http://127.0.0.1:8765` (or `http://localhost:8765`), then press **Check**. Chrome asks
once for access to this computer: the manifest lists only the team's server, so installing the
extension asks about nothing else.

```bash
uv run --project packages/qazaq_nlp python apps/playground/server.py
```

It needs the local `data/` folder (see `apps/playground/README.md`).

Any other `https` server (for example a public copy that runs `server.py --public`) can be typed
in the popup too; Chrome asks for permission to reach it first. Plain `http` is accepted only
for this computer (`127.0.0.1`, `localhost`), so typed text never crosses the network
unencrypted.

Without the models, try it with the stub server: the real HTTP handler with canned answers.

```bash
uv run --project packages/qazaq_nlp python apps/extension/test/stub_server.py
```

It also serves a test page on http://127.0.0.1:8766 with every kind of field.

## Publish

Zip the files a browser needs (no tests, no tools), for the Chrome Web Store and for
addons.mozilla.org:

```bash
uv run --project packages/qazaq_nlp python apps/extension/tools/pack.py --unpacked
```

It writes `dist/shala-qazaq-extension-<version>.zip` (Chrome) and
`dist/shala-qazaq-extension-<version>-firefox.zip` (Firefox), and with `--unpacked` a folder
next to each to load by hand. The Chrome Web Store listing is ready in
[`store/`](store/): texts in Russian, Kazakh and English, the privacy form answers, four
screenshots and the promo tile, and the steps in [`store/README.md`](store/README.md). The
privacy policy is https://shala.alimberdi.tech/privacy (`apps/playground/static/privacy.html`,
linked from the popup).

Before the store approves it, share the zip: unpack it and use **Load unpacked**.

Firefox: the steps and texts for addons.mozilla.org are in
[`store/firefox.md`](store/firefox.md). Check the build with Mozilla's own linter first:

```bash
cd dist/shala-qazaq-extension-<version>-firefox && npx web-ext@10.8.0 lint
```

### What differs in Firefox

The code is the same; `pack.py` changes only the manifest (`firefox_manifest`):

- The background runs as a module script (`background.scripts`): Firefox has no service worker
  for extensions.
- `browser_specific_settings.gecko`: the add-on id `shala-qazaq@alimberdi.tech` (it can never
  change) and `data_collection_permissions`, the data Firefox names at install and asks consent
  for: personal communications and website content, the same two as in the Chrome form.
  Firefox 140 is the first with that consent screen, so it is the minimum.
- No `gecko_android`: with it AMO offers the add-on on Firefox for Android and locks that choice.
- No `minimum_chrome_version`.

Two things in the code are there for Firefox: site patterns carry no port (`sitePattern`), as
Firefox patterns cannot hold one, and the texts say "the browser" where they said "Chrome".

## Keys

| Key | What it does |
|---|---|
| Tab | accepts the first suggestion, only while the strip is shown |
| Alt+1, Alt+2, Alt+3 | accepts that suggestion |
| Esc | hides the strip |
| Space | finishes the word; autocorrect may replace it |
| Backspace right after a replacement | puts the typed word back (once) |

A fix or a completion replaces the word being typed. A next word is added with a space after it.
A word you took back with Backspace is not fixed again while you stay in that field.

## Privacy

- On pages Chrome keeps every extension off (its store, `chrome://`, other extensions, the PDF
  viewer) the popup offers no switch. It asks Chrome instead of keeping a list: with `activeTab`
  it runs an empty script in the tab, and a refusal means the page is closed.
- Off by default on every site, and without access to any. Turning a site on in the popup asks
  Chrome for that one site (`chrome.permissions.request`); turning it off gives the access back.
  The background worker registers the page script only for sites that are on and allowed
  (`chrome.scripting.registerContentScripts`) and starts it in tabs that are already open. There
  is also a global pause.
- Never works in password fields, fields with `autocomplete` of `cc-*`, `one-time-code`,
  `current-password` or `new-password`, inputs of type email, number, tel, url or search, and
  anything inside an element with `data-shala-off`. Only `<textarea>`, `<input type="text">`
  and editable elements are used.
- Sends only the current line up to the caret, at most the last 300 characters.
- All requests go through the background service worker. Pages never see the server address
  and their CORS and CSP rules do not apply.
- Nothing typed is logged, in the extension or in the server.
- The extension asks for `storage`, `activeTab` (so the popup knows the current site),
  `scripting` and the team's server. Sites and any other server (one on this computer too) are
  optional host permissions, granted one by one, so installing it names only the team's server.

## How it works

| File | Job |
|---|---|
| `manifest.json` | permissions, the popup |
| `background.js` | the only code that talks to the server; keeps the page script on the allowed sites |
| `content.js` | runs on allowed sites only; loads `content/main.js` while the site is on |
| `content/main.js` | watches the focused field: debounced suggestions, autocorrect on space, keys |
| `content/field.js` | reads the text before the caret and replaces it in all kinds of fields |
| `content/strip.js` | the strip under the caret and the short glow over a changed word, in a closed Shadow DOM |
| `lib/text.js` | what to send, when to replace, undo state (pure, tested in Node) |
| `lib/fields.js` | which fields are allowed (pure, tested in Node) |
| `lib/settings.js` | stored settings and server addresses (pure, tested in Node) |
| `lib/i18n.js`, `lib/*-texts.js` | the language of the popup and the guide, and their words in three languages |
| `popup.*` | the popup |
| `welcome.*` | the guide opened after install |
| `theme.css` | fonts and colours shared by the popup and the guide |
| `store/` | the Chrome Web Store listing, its images and `source/shoot.py` that makes them |
| `tools/make_icons.py` | draws `icons/*.png` with the standard library |

The popup font is Inter from `@fontsource-variable/inter` 5.3.0 (SIL Open Font License,
`fonts/LICENSE`), the same files as in the playground. The strip on pages uses the system font.

Stale answers are dropped: every suggestion request has an id, a newer request cancels the older
one in the background, and an answer is shown only if the text before the caret is still the
text that was sent. A replacement on space is made only if the field still ends, at the caret,
with the same word and the space it asked about.

Edits go through `document.execCommand("insertText")`, so the page (React too) sees them as
typing and Ctrl+Z works. If an editor refuses it, the text is set directly and an `input` event
is sent.

## Tests

Pure logic, with Node's built-in runner (CI runs this):

```bash
cd apps/extension
node --test
```

End to end, in a real Chromium with the unpacked extension and the stub server (not in CI; it
downloads a browser):

```bash
uv run --project packages/qazaq_nlp --with playwright==1.65.3 python -m playwright install chromium
uv run --project packages/qazaq_nlp --with playwright==1.65.3 \
    python apps/extension/test/e2e.py --shots /tmp/shala-shots
```

It checks that the site is off by default, the strip, Tab, Alt+2, Esc, autocorrect on space,
Backspace undo, a late answer that must not change newer text, the `<input>` and editable div,
the private fields, the pause and the popup.

The same in Firefox, with the Firefox manifest (needs Firefox installed; Selenium fetches
geckodriver):

```bash
uv run --project packages/qazaq_nlp --with selenium==4.54.0 \
    python apps/extension/test/e2e_firefox.py --shots /tmp/shala-shots
```

WebDriver may not touch extension pages in Firefox, so it does not drive the popup; it checks
the welcome page, off by default, the script on one site, autocorrect, Tab, the editable div,
that a page Firefox keeps extensions off refuses the popup's check, and turning a site off.

## Known limits

- Rich editors (Google Docs, some chat apps) are a best effort. Simple editable divs work.
- Only the top frame of a page; editors inside iframes are not used.
- If you type the next word before the server answers, the finished word is left as typed.
- Autocorrect runs on space only, not on punctuation or Enter.
- Chrome and Firefox desktop. Firefox for Android is not checked yet.
- Tabs that were open before the extension was installed or reloaded need a page reload.
- The keyboard modules are web-accessible resources, so a page could tell the extension is
  installed. Chrome's `use_dynamic_url` would hide that, but it breaks module imports.
