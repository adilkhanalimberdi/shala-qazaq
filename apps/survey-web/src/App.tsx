import { useEffect, useRef, useState } from "react";
import { api, ApiError, countWords, deviceId, type Config, type Kind, type Prompt } from "./api";
import { strings, type Lang, type Strings } from "./i18n";
import { Turnstile } from "./Turnstile";

type Layout = "yes" | "no" | "unsure";
type Screen = "intro" | "task" | "done";
const MAX_EXTRA = 5;
const KZ_LETTERS = new Set("әғқңөұүһі");

function initialLang(): Lang {
  try {
    const saved = localStorage.getItem("survey.lang");
    if (saved === "kk" || saved === "ru") return saved;
  } catch {
    // storage unavailable
  }
  return "kk";
}

function errorText(t: Strings, code: string, minWords: number): string {
  switch (code) {
    case "too_short":
      return t.errors.too_short(minWords);
    case "too_long":
    case "rate_limited":
    case "session_expired":
    case "turnstile_failed":
    case "network":
      return t.errors[code];
    default:
      return t.errors.generic;
  }
}

function Keycaps({ word, className = "" }: { word: string; className?: string }) {
  return (
    <span className={`keycaps ${className}`} aria-hidden="true">
      {[...word].map((ch, i) => (
        <span key={i} className={KZ_LETTERS.has(ch.toLowerCase()) ? "key key--kz" : "key"}>
          {ch}
        </span>
      ))}
    </span>
  );
}

function HeroKeys() {
  // калай → қалай: the one thing this whole project is about.
  return (
    <span className="keycaps hero-keys" aria-hidden="true">
      <span className="key key--flip">
        <span className="flip-from">к</span>
        <span className="flip-to">қ</span>
      </span>
      {[..."алай"].map((ch, i) => (
        <span key={i} className="key">
          {ch}
        </span>
      ))}
    </span>
  );
}

export function App() {
  const [lang, setLang] = useState<Lang>(initialLang);
  const t = strings[lang];
  const [config, setConfig] = useState<Config | null>(null);
  const [configError, setConfigError] = useState(false);
  const [screen, setScreen] = useState<Screen>("intro");

  const [consent, setConsent] = useState(false);
  const [layout, setLayout] = useState<Layout | null>(null);
  const [captcha, setCaptcha] = useState<string | null>(null);
  const [captchaReset, setCaptchaReset] = useState(0);
  const [honeypot, setHoneypot] = useState("");

  const [token, setToken] = useState("");
  const [queue, setQueue] = useState<Prompt[]>([]);
  const [step, setStep] = useState(0);
  const [total, setTotal] = useState(2);
  const [extra, setExtra] = useState(0);
  const [exhausted, setExhausted] = useState(false);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    document.documentElement.lang = lang;
    document.title = t.title;
    try {
      localStorage.setItem("survey.lang", lang);
    } catch {
      // storage unavailable
    }
  }, [lang, t.title]);

  useEffect(() => {
    api.config().then(setConfig, () => setConfigError(true));
  }, []);

  const canStart = consent && layout !== null && captcha !== null && !busy;

  async function startSession() {
    if (!config || !layout || !captcha) {
      setError(t.needConsent);
      return;
    }
    setBusy(true);
    setError("");
    try {
      const res = await api.start({
        turnstile_token: captcha,
        consent: true,
        consent_version: config.consent_version,
        ui_lang: lang,
        kk_layout: layout,
        device_id: deviceId(),
        website: honeypot,
      });
      setToken(res.session_token);
      setQueue(res.prompts);
      setTotal(res.prompts.length);
      setStep(0);
      setScreen("task");
    } catch (e) {
      setError(errorText(t, e instanceof ApiError ? e.code : "generic", 0));
      setCaptcha(null);
      setCaptchaReset((n) => n + 1);
    } finally {
      setBusy(false);
    }
  }

  function onAnswered() {
    if (step + 1 < queue.length) {
      setStep(step + 1);
    } else {
      setScreen("done");
    }
  }

  async function askMore() {
    setBusy(true);
    setError("");
    const kind: Kind = extra % 2 === 0 ? "explain" : "rewrite";
    try {
      const res = await api.next(token, kind);
      setQueue((q) => [...q, res.prompt]);
      setStep(queue.length);
      setTotal(1);
      setExtra((n) => n + 1);
      setScreen("task");
    } catch (e) {
      const code = e instanceof ApiError ? e.code : "generic";
      if (code === "no_prompt" || code === "rate_limited") setExhausted(true);
      else setError(errorText(t, code, 0));
    } finally {
      setBusy(false);
    }
  }

  const prompt = queue[step];

  return (
    <div className="page">
      <header className="topbar">
        <span className="brand">SDU NLP</span>
        <div className="lang" role="group" aria-label="Тіл / Язык">
          {(["kk", "ru"] as const).map((l) => (
            <button
              key={l}
              type="button"
              className={l === lang ? "lang__btn is-active" : "lang__btn"}
              aria-pressed={l === lang}
              onClick={() => setLang(l)}
            >
              {strings[l].langName}
            </button>
          ))}
        </div>
      </header>

      <main className="main">
        {screen === "intro" && (
          <section className="intro">
            <HeroKeys />
            <h1 className="title">{t.title}</h1>
            <p className="lead">{t.lead}</p>

            <div className="data">
              <h2 className="data__title">{t.dataTitle}</h2>
              <ul className="data__list">
                {t.dataPoints.map((p) => (
                  <li key={p}>{p}</li>
                ))}
              </ul>
            </div>

            <label className="check">
              <input
                type="checkbox"
                checked={consent}
                onChange={(e) => setConsent(e.target.checked)}
              />
              <span>{t.consent}</span>
            </label>

            <fieldset className="choice">
              <legend>{t.layoutQuestion}</legend>
              <div className="choice__row">
                {(["yes", "no", "unsure"] as const).map((v) => (
                  <label key={v} className={layout === v ? "pill is-active" : "pill"}>
                    <input
                      type="radio"
                      name="layout"
                      value={v}
                      checked={layout === v}
                      onChange={() => setLayout(v)}
                    />
                    {t.layoutOptions[v]}
                  </label>
                ))}
              </div>
            </fieldset>

            <div className="hp" aria-hidden="true">
              <label>
                Website
                <input
                  tabIndex={-1}
                  autoComplete="off"
                  value={honeypot}
                  onChange={(e) => setHoneypot(e.target.value)}
                />
              </label>
            </div>

            {config && (
              <Turnstile
                siteKey={config.turnstile_site_key}
                resetKey={captchaReset}
                onToken={setCaptcha}
              />
            )}

            {(error || configError) && (
              <p className="error" role="alert">
                {configError ? t.errors.network : error}
              </p>
            )}

            <button type="button" className="primary" disabled={!canStart} onClick={startSession}>
              {busy ? t.starting : t.start}
            </button>
            {!canStart && !busy && <p className="hint">{t.needConsent}</p>}
          </section>
        )}

        {screen === "task" && prompt && config && (
          <Task
            key={prompt.id}
            t={t}
            lang={lang}
            prompt={prompt}
            index={extra > 0 ? 1 : step + 1}
            total={total}
            token={token}
            limits={config.limits[prompt.kind]}
            honeypot={honeypot}
            onDone={onAnswered}
          />
        )}

        {screen === "done" && (
          <section className="done">
            <Keycaps word="рақмет" />
            <h1 className="title" tabIndex={-1}>
              {t.doneTitle}
            </h1>
            <p className="lead">{exhausted || extra >= MAX_EXTRA ? t.enough : t.doneText}</p>
            {error && (
              <p className="error" role="alert">
                {error}
              </p>
            )}
            {!exhausted && extra < MAX_EXTRA && (
              <button type="button" className="secondary" disabled={busy} onClick={askMore}>
                {t.more}
              </button>
            )}
          </section>
        )}
      </main>

      <footer className="footer">{t.footer}</footer>
    </div>
  );
}

interface TaskProps {
  t: Strings;
  lang: Lang;
  prompt: Prompt;
  index: number;
  total: number;
  token: string;
  limits: { min_words: number; max_chars: number };
  honeypot: string;
  onDone: () => void;
}

function Task({ t, lang, prompt, index, total, token, limits, honeypot, onDone }: TaskProps) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [pasteNote, setPasteNote] = useState(false);
  const keystrokes = useRef(0);
  const startedAt = useRef<number | null>(null);
  const heading = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    heading.current?.focus();
  }, []);

  const words = countWords(text);
  const enough = words >= limits.min_words;
  const instruction = lang === "kk" ? prompt.text_kk : prompt.text_ru;

  function blockPaste(e: { preventDefault: () => void }) {
    e.preventDefault();
    setPasteNote(true);
  }

  function onBeforeInput(e: React.FormEvent<HTMLTextAreaElement>) {
    const type = (e.nativeEvent as InputEvent).inputType ?? "";
    if (type === "insertFromPaste" || type === "insertFromDrop") {
      blockPaste(e);
      return;
    }
    if (startedAt.current === null) startedAt.current = performance.now();
    keystrokes.current += 1;
  }

  async function submit() {
    if (!enough) {
      setError(t.errors.too_short(limits.min_words));
      return;
    }
    setBusy(true);
    setError("");
    try {
      await api.answer(token, {
        prompt_id: prompt.id,
        text,
        ms_elapsed: Math.round(performance.now() - (startedAt.current ?? performance.now())),
        keystrokes: keystrokes.current,
        pasted: false,
        website: honeypot,
      });
      onDone();
    } catch (e) {
      setError(errorText(t, e instanceof ApiError ? e.code : "generic", limits.min_words));
      setBusy(false);
    }
  }

  return (
    <section className="task">
      {total > 1 && (
        <div className="progress" aria-label={t.stepOf(index, total)}>
          <span className="progress__label">
            {index} / {total}
          </span>
          <span className="progress__track">
            <span className="progress__fill" style={{ width: `${(index / total) * 100}%` }} />
          </span>
        </div>
      )}

      <h1 className="prompt" ref={heading} tabIndex={-1}>
        {instruction}
      </h1>

      {prompt.kind === "rewrite" && prompt.target && (
        <figure className="bubble">
          <figcaption className="bubble__from">{t.rewriteFrom}</figcaption>
          <blockquote className="bubble__text" lang="kk">
            {prompt.target}
          </blockquote>
        </figure>
      )}

      <p className="hint">{prompt.kind === "explain" ? t.explainHint : t.rewriteHint}</p>

      <div className="composer">
        <label className="sr-only" htmlFor="answer">
          {instruction}
        </label>
        <textarea
          id="answer"
          className="composer__input"
          rows={prompt.kind === "explain" ? 6 : 3}
          maxLength={limits.max_chars}
          placeholder={t.placeholder}
          value={text}
          autoComplete="off"
          autoCorrect="off"
          autoCapitalize="off"
          spellCheck={false}
          data-gramm="false"
          onBeforeInput={onBeforeInput}
          onPaste={blockPaste}
          onDrop={blockPaste}
          onChange={(e) => {
            setText(e.target.value);
            if (error) setError("");
          }}
        />
        <div className="composer__bar">
          <span className={enough ? "counter is-enough" : "counter"} aria-live="polite">
            {t.words(words, limits.min_words)}
          </span>
          <button type="button" className="primary" disabled={busy} onClick={submit}>
            {busy ? t.sending : t.send}
          </button>
        </div>
      </div>

      {pasteNote && <p className="note">{t.noPaste}</p>}
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
