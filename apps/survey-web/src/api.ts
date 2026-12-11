export type Kind = "explain" | "rewrite";

export interface Prompt {
  id: number;
  kind: Kind;
  text_kk: string;
  text_ru: string;
  target: string | null;
}

export interface Config {
  turnstile_site_key: string;
  consent_version: string;
  limits: Record<Kind, { min_words: number; max_chars: number }>;
}

export class ApiError extends Error {
  constructor(public code: string) {
    super(code);
  }
}

async function request<T>(path: string, init: RequestInit = {}, token?: string): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" };
  if (init.body) headers["Content-Type"] = "application/json";
  if (token) headers.Authorization = `Bearer ${token}`;
  let resp: Response;
  try {
    resp = await fetch(path, { ...init, headers, credentials: "omit", cache: "no-store" });
  } catch {
    throw new ApiError("network");
  }
  let data: unknown = null;
  try {
    data = await resp.json();
  } catch {
    // fall through
  }
  if (!resp.ok) {
    const code = (data as { error?: unknown } | null)?.error;
    throw new ApiError(typeof code === "string" ? code : "generic");
  }
  return data as T;
}

export const api = {
  config: () => request<Config>("/api/config"),
  start: (body: {
    turnstile_token: string;
    consent: boolean;
    consent_version: string;
    ui_lang: "kk" | "ru";
    kk_layout: "yes" | "no" | "unsure";
    device_id: string;
    website: string;
  }) =>
    request<{ session_token: string; prompts: Prompt[] }>("/api/sessions", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  next: (token: string, kind: Kind) =>
    request<{ prompt: Prompt }>(
      "/api/sessions/next",
      { method: "POST", body: JSON.stringify({ kind }) },
      token,
    ),
  answer: (
    token: string,
    body: {
      prompt_id: number;
      text: string;
      ms_elapsed: number;
      keystrokes: number;
      pasted: boolean;
      website: string;
    },
  ) =>
    request<{ ok: boolean }>(
      "/api/responses",
      { method: "POST", body: JSON.stringify(body) },
      token,
    ),
};

export function deviceId(): string {
  const key = "survey.device";
  const fresh = (): string => {
    if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
    const b = crypto.getRandomValues(new Uint8Array(16));
    b[6] = ((b[6] ?? 0) & 0x0f) | 0x40;
    b[8] = ((b[8] ?? 0) & 0x3f) | 0x80;
    const h = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
    return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
  };
  try {
    const existing = localStorage.getItem(key);
    if (existing && /^[0-9a-f-]{36}$/.test(existing)) return existing;
    const id = fresh();
    localStorage.setItem(key, id);
    return id;
  } catch {
    return fresh();
  }
}

const WORD_RE = /\p{L}+(?:[-'’]\p{L}+)*/gu;
// Counts distinct words of 2+ letters, same rule as the server ("а а а а" is one word).
export const countWords = (text: string) =>
  new Set((text.toLowerCase().match(WORD_RE) ?? []).filter((w) => [...w].length >= 2)).size;
