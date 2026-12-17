// What the extension keeps in chrome.storage.local and how the server address is checked.

/** The team's server with the shared model (`docs/deployment.md`, section Keyboard). */
export const DEFAULT_SERVER = "https://shala.alimberdi.tech";

export const DEFAULTS = Object.freeze({
  server: DEFAULT_SERVER,
  paused: false,
  fixOnSpace: true,
  sites: {},
});

// Servers the manifest may reach without asking (`host_permissions`). A server on this computer
// is asked for when the writer types it, so installing the extension shows only the team's one.
const KNOWN_SERVERS = new Set([DEFAULT_SERVER]);
const LOCAL_HOSTS = new Set(["127.0.0.1", "localhost"]);

/** The stored values with defaults filled in; wrong types fall back to the default. */
export function readState(stored) {
  const raw = stored ?? {};
  const server = normalizeServer(raw.server) ?? DEFAULT_SERVER;
  return {
    server,
    paused: typeof raw.paused === "boolean" ? raw.paused : DEFAULTS.paused,
    fixOnSpace: typeof raw.fixOnSpace === "boolean" ? raw.fixOnSpace : DEFAULTS.fixOnSpace,
    sites: raw.sites && typeof raw.sites === "object" ? raw.sites : {},
  };
}

/** Whether the extension works on pages of `origin`. Off until the writer turns it on. */
export function isSiteOn(state, origin) {
  return !state.paused && isWebOrigin(origin) && state.sites[origin] === true;
}

/** Only ordinary web pages can be turned on. */
export function isWebOrigin(origin) {
  return typeof origin === "string" && /^https?:\/\/[^/]+$/.test(origin);
}

/**
 * The origin of a server address the writer typed, or null when it is not allowed.
 * Plain http only for this computer: typed text must not cross the network unencrypted.
 */
export function normalizeServer(address) {
  if (typeof address !== "string") return null;
  let url;
  try {
    url = new URL(address.trim());
  } catch {
    return null;
  }
  if (url.username || url.password) return null;
  if (url.protocol === "https:") return url.origin;
  if (url.protocol === "http:" && LOCAL_HOSTS.has(url.hostname)) return url.origin;
  return null;
}

/** The permission pattern to request for `server`, or null when the manifest already has it. */
export function permissionFor(server) {
  if (KNOWN_SERVERS.has(server)) return null;
  // Another port on this computer: a pattern without a port covers them all.
  if (server.startsWith("http:")) return `http://${new URL(server).hostname}/*`;
  return `${server}/*`;
}

/**
 * The permission and script pattern for every page of a site. Without the port: Firefox's
 * patterns cannot hold one, and in both browsers a pattern without a port covers every port.
 * The page script still checks the exact site (with its port) before it does anything.
 */
export function sitePattern(origin) {
  const url = new URL(origin);
  return `${url.protocol}//${url.hostname}/*`;
}

/** The site of a permission pattern such as "https://example.com/*", or null for any other. */
export function originOfPattern(pattern) {
  if (typeof pattern !== "string" || !pattern.endsWith("/*")) return null;
  const origin = pattern.slice(0, -2);
  return isWebOrigin(origin) && !origin.includes("*") ? origin : null;
}

/** The sites the writer turned on, in a stable order. */
export function turnedOnSites(sites) {
  if (!sites || typeof sites !== "object") return [];
  return Object.keys(sites)
    .filter((origin) => sites[origin] === true && isWebOrigin(origin))
    .sort();
}
