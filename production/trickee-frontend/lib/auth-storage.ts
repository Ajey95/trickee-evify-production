import type { User } from "@/types";

const PROFILE_CACHE_KEY = "trickee:user-profile";
const ACCESS_TOKEN_KEY = "trickee:access-token";
const REFRESH_TOKEN_KEY = "trickee:refresh-token";
const ACCESS_TOKEN_EXPIRES_AT_KEY = "trickee:access-token-expires-at";
export const AUTH_SESSION_EVENT = 'trickee:auth-session-changed';
let authSessionVersion = 0;
let knownAccess: string | null | undefined;
let knownRefresh: string | null | undefined;
export function readAuthSessionVersion() {
  if (typeof window === 'undefined') return authSessionVersion;
  const access = window.localStorage.getItem(ACCESS_TOKEN_KEY);
  const refresh = window.localStorage.getItem(REFRESH_TOKEN_KEY);
  if (access !== knownAccess || refresh !== knownRefresh) {
    knownAccess = access; knownRefresh = refresh; authSessionVersion++;
  }
  return authSessionVersion;
}
export function isAuthSessionEvent(event: Event) {
  if (event.type !== 'storage') return event.type === AUTH_SESSION_EVENT;
  const key = (event as StorageEvent).key;
  return !key || key.startsWith('trickee:access-token') || key === REFRESH_TOKEN_KEY;
}

export function readCachedProfile() {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(PROFILE_CACHE_KEY);
    return raw ? (JSON.parse(raw) as User) : null;
  } catch {
    return null;
  }
}

export function writeCachedProfile(user: User | null) {
  if (typeof window === "undefined") return;
  if (!user) {
    window.sessionStorage.removeItem(PROFILE_CACHE_KEY);
    return;
  }
  window.sessionStorage.setItem(PROFILE_CACHE_KEY, JSON.stringify(user));
}

export function readAccessToken() {
  if (typeof window === "undefined") return undefined;
  const token = window.localStorage.getItem(ACCESS_TOKEN_KEY) || undefined;
  const expiresAt = Number(
    window.localStorage.getItem(ACCESS_TOKEN_EXPIRES_AT_KEY) || "0",
  );
  if (token && (!expiresAt || Date.now() < expiresAt)) return token;
  return undefined;
}

export function readRefreshToken() {
  if (typeof window === "undefined") return undefined;
  return window.localStorage.getItem(REFRESH_TOKEN_KEY) || undefined;
}

export function writeAuthSession(data?: {
  access_token?: string;
  refresh_token?: string;
  expires_in_seconds?: number;
  user?: User;
}, kind: 'session' | 'refresh' = 'session') {
  if (typeof window === "undefined") return;
  if (!data?.access_token) {
    window.localStorage.removeItem(ACCESS_TOKEN_KEY);
    window.localStorage.removeItem(REFRESH_TOKEN_KEY);
    window.localStorage.removeItem(ACCESS_TOKEN_EXPIRES_AT_KEY);
    writeCachedProfile(null);
    authSessionVersion++;
    knownAccess = knownRefresh = null;
    window.dispatchEvent(new CustomEvent(AUTH_SESSION_EVENT, { detail: { kind: 'session' } }));
    return;
  }
  window.localStorage.setItem(ACCESS_TOKEN_KEY, data.access_token);
  if (data.refresh_token)
    window.localStorage.setItem(REFRESH_TOKEN_KEY, data.refresh_token);
  if (data.expires_in_seconds) {
    window.localStorage.setItem(
      ACCESS_TOKEN_EXPIRES_AT_KEY,
      String(Date.now() + data.expires_in_seconds * 1000),
    );
  } else {
    window.localStorage.removeItem(ACCESS_TOKEN_EXPIRES_AT_KEY);
  }
  if (data.user) writeCachedProfile(data.user);
  authSessionVersion++;
  knownAccess = window.localStorage.getItem(ACCESS_TOKEN_KEY);
  knownRefresh = window.localStorage.getItem(REFRESH_TOKEN_KEY);
  window.dispatchEvent(new CustomEvent(AUTH_SESSION_EVENT, { detail: { kind, user: data.user } }));
}
