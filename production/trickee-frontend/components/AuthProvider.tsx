"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import type { User } from "@/types";
import {
  readAccessToken,
  readRefreshToken,
  writeAuthSession,
  writeCachedProfile,
  AUTH_SESSION_EVENT,
} from "@/lib/auth-storage";

type AuthState = "loading" | "authenticated" | "unauthenticated";

type AuthContextValue = {
  status: AuthState;
  user: User | null;
  authError: string | null;
  reauthorizing: boolean;
  refreshUser: () => Promise<User | null>;
  signOut: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);
type CurrentUserResult = { user: User | null; error: string | null };

async function fetchCurrentUser(): Promise<CurrentUserResult> {
  const { api } = await import("@/lib/api");
  const result = await api.auth.me();
  if (!result.success) {
    return { user: null, error: result.error || "Unable to access workspace." };
  }
  return { user: result.data, error: null };
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  // Server and first client render must agree. Browser storage is read only
  // after hydration; a cached profile is never proof of an active session.
  const [user, setUser] = useState<User | null>(null);
  const [status, setStatus] = useState<AuthState>("loading");
  const [authError, setAuthError] = useState<string | null>(null);
  const [reauthorizing, setReauthorizing] = useState(false);
  const generation = useRef(0);
  const mounted = useRef(true);
  const confirmed = useRef<User | null>(null);

  const refreshUser = useCallback(async () => {
    const request = ++generation.current;
    setReauthorizing(Boolean(confirmed.current));
    if (!confirmed.current) setStatus('loading');
    const { user: nextUser, error } = await fetchCurrentUser();
    if (!mounted.current || request !== generation.current) return null;
    confirmed.current = nextUser;
    writeCachedProfile(nextUser);
    setUser(nextUser);
    setAuthError(error);
    setStatus(nextUser ? "authenticated" : "unauthenticated");
    setReauthorizing(false);
    return nextUser;
  }, []);

  useEffect(() => {
    mounted.current = true;
    const discard = () => {
      generation.current++;
      confirmed.current = null;
      setUser(null);
      setAuthError(null);
      setReauthorizing(false);
      writeCachedProfile(null);
    };
    const identity = (value: User | null | undefined) => value ? JSON.stringify([
      value.id, value.role, value.fleet_id ?? null, value.driver_id ?? null,
      value.access_mode ?? 'full', [...(value.capabilities || [])].sort(), value.is_active !== false,
    ]) : '';
    const changed = (event?: Event) => {
      if (event?.type === 'storage') {
        const key = (event as StorageEvent).key;
        if (key && !key.startsWith('trickee:access-token') && key !== 'trickee:refresh-token') return;
      }
      const detail = (event as CustomEvent<{ kind?: string; user?: User }> | undefined)?.detail;
      const sameConfirmedRefresh = detail?.kind === 'refresh' && confirmed.current &&
        identity(detail.user) === identity(confirmed.current);
      const unconfirmedStoredRotation = event?.type === 'storage' && confirmed.current &&
        Boolean(readAccessToken() || readRefreshToken());
      // A refresh response supplies a database-derived user, but it still
      // requires current Me confirmation before facts or commands resume.
      // Another tab cannot supply a confirmed new subject. Keep only the old
      // hidden workspace identity until current Me confirms or replaces it.
      if (!sameConfirmedRefresh && !unconfirmedStoredRotation) discard();
      if (!readAccessToken() && !readRefreshToken()) {
        discard();
        setStatus('unauthenticated');
      } else void refreshUser();
    };
    window.addEventListener(AUTH_SESSION_EVENT, changed);
    window.addEventListener('storage', changed);
    changed();

    return () => {
      mounted.current = false;
      generation.current++;
      window.removeEventListener(AUTH_SESSION_EVENT, changed);
      window.removeEventListener('storage', changed);
    };
  }, [refreshUser]);

  const signOut = useCallback(async () => {
    generation.current++;
    confirmed.current = null;
    setUser(null);
    setAuthError(null);
    setStatus('unauthenticated');
    setReauthorizing(false);
    const { api, resetApiClientState } = await import("@/lib/api");
    const refreshToken = readRefreshToken();
    writeAuthSession(undefined);
    writeCachedProfile(null);
    setUser(null);
    setAuthError(null);
    setStatus("unauthenticated");
    resetApiClientState();
    if (refreshToken) await api.auth.logout(refreshToken);
  }, []);

  const value = useMemo(
    () => ({ status, user, authError, reauthorizing, refreshUser, signOut }),
    [status, user, authError, reauthorizing, refreshUser, signOut],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
