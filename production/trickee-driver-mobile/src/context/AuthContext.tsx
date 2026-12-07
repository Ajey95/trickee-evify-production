import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Keychain from 'react-native-keychain';
import React, {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
} from 'react';
import {Features} from '../config';
import {api, ApiError} from '../services/api';
import type {LoginResponse, User} from '../services/types';

const TOKEN_KEY = 'trickee.accessToken';
const REFRESH_TOKEN_KEY = 'trickee.refreshToken';
const AUTH_KEYCHAIN_SERVICE = 'com.trickeeandroid.auth';

type StoredSession = {
  accessToken: string;
  refreshToken?: string;
};

type AuthSession = {
  key: object;
  token: string;
  user: User;
};

let storageTail = Promise.resolve();
function inAuthStorage<T>(operation: () => Promise<T>) {
  const next = storageTail.then(operation);
  storageTail = next.then(
    () => undefined,
    () => undefined,
  );
  return next;
}

async function saveStoredSession(session: StoredSession) {
  await Keychain.setGenericPassword(
    'trickee-session',
    JSON.stringify(session),
    {
      service: AUTH_KEYCHAIN_SERVICE,
      accessible: Keychain.ACCESSIBLE.WHEN_UNLOCKED_THIS_DEVICE_ONLY,
    },
  );
}

async function clearStoredSession() {
  await Keychain.resetGenericPassword({service: AUTH_KEYCHAIN_SERVICE});
  await AsyncStorage.multiRemove([TOKEN_KEY, REFRESH_TOKEN_KEY]);
}

async function readStoredSession(): Promise<StoredSession | null> {
  const credentials = await Keychain.getGenericPassword({
    service: AUTH_KEYCHAIN_SERVICE,
  });
  if (credentials) {
    try {
      return JSON.parse(credentials.password) as StoredSession;
    } catch {
      await clearStoredSession();
      return null;
    }
  }

  // Move sessions created by older app versions out of plain AsyncStorage.
  const [[, accessToken], [, refreshToken]] = await AsyncStorage.multiGet([
    TOKEN_KEY,
    REFRESH_TOKEN_KEY,
  ]);
  if (!accessToken) return null;
  const migrated = {accessToken, refreshToken: refreshToken || undefined};
  await saveStoredSession(migrated);
  await AsyncStorage.multiRemove([TOKEN_KEY, REFRESH_TOKEN_KEY]);
  return migrated;
}

type AuthContextValue = {
  token: string | null;
  user: User | null;
  sessionKey: object | null;
  isCurrentSession: (key: object | null) => boolean;
  loading: boolean;
  error: string | null;
  login: (email: string, password: string) => Promise<void>;
  googleLogin: (idToken: string) => Promise<void>;
  logout: () => Promise<void>;
  restore: () => Promise<boolean>;
  setUser: (user: User, key: object) => void;
};

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{children: React.ReactNode}> = ({
  children,
}) => {
  const [session, setSession] = useState<AuthSession | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const restoringRef = useRef(false);
  const operation = useRef(0);
  const currentKey = useRef<object | null>(null);
  const token = session?.token ?? null;
  const user = session?.user ?? null;
  const sessionKey = session?.key ?? null;

  const commitSession = useCallback(
    (identity: {token: string; user: User} | null) => {
      const next = identity ? {...identity, key: {}} : null;
      currentKey.current = next?.key ?? null;
      setSession(next);
    },
    [],
  );
  const isCurrentSession = useCallback(
    (key: object | null) => !!key && currentKey.current === key,
    [],
  );
  const persistSession = useCallback(
    (data: LoginResponse, isCurrent: () => boolean, refreshToken?: string) =>
      inAuthStorage(async () => {
        if (!isCurrent()) return false;
        const previous = await readStoredSession();
        if (!isCurrent()) return false;
        await saveStoredSession({
          accessToken: data.access_token,
          refreshToken: data.refresh_token || refreshToken,
        });
        if (!isCurrent()) {
          if (previous) await saveStoredSession(previous);
          else await clearStoredSession();
          return false;
        }
        commitSession({token: data.access_token, user: data.user});
        return true;
      }),
    [commitSession],
  );

  const login = useCallback(
    async (email: string, password: string) => {
      const attempt = ++operation.current;
      setLoading(true);
      setError(null);
      try {
        const data = await api.login(email, password);
        await persistSession(data, () => operation.current === attempt);
      } catch (err) {
        if (operation.current !== attempt) return;
        if (
          Features.mockBackendFallback &&
          err instanceof ApiError &&
          err.isNetwork
        ) {
          console.warn('Backend unreachable. Using mock session for demo.');
          const mockToken = 'mock-session-token';
          const mockUser: User = {
            id: 'mock-user-id',
            email,
            full_name: 'Demo Driver',
            role: 'driver',
          };
          commitSession({token: mockToken, user: mockUser});
          return;
        }
        const message =
          err instanceof ApiError
            ? err.message
            : 'Unable to sign in. Please try again.';
        setError(message);
        throw err;
      } finally {
        if (operation.current === attempt) setLoading(false);
      }
    },
    [commitSession, persistSession],
  );

  const googleLogin = useCallback(
    async (idToken: string) => {
      const attempt = ++operation.current;
      setLoading(true);
      setError(null);
      try {
        const data = await api.googleLogin(idToken);
        await persistSession(data, () => operation.current === attempt);
      } catch (err) {
        if (operation.current !== attempt) return;
        const message =
          err instanceof ApiError
            ? err.message
            : 'Unable to sign in with Google. Please try again.';
        setError(message);
        throw err;
      } finally {
        if (operation.current === attempt) setLoading(false);
      }
    },
    [persistSession],
  );

  const logout = useCallback(async () => {
    if (!isCurrentSession(sessionKey)) return;
    ++operation.current;
    commitSession(null);
    setError(null);
    setLoading(false);
    const savedRefreshToken = await inAuthStorage(async () => {
      const stored = await readStoredSession();
      await clearStoredSession();
      return stored?.accessToken === token ? stored.refreshToken : undefined;
    });
    if (token) {
      api.logout(token, savedRefreshToken).catch(() => undefined);
    }
  }, [token, sessionKey, isCurrentSession, commitSession]);

  const restore = useCallback(async () => {
    if (restoringRef.current) {
      return token != null;
    }
    restoringRef.current = true;
    const attempt = operation.current;
    const key = currentKey.current;
    const isCurrent = () =>
      operation.current === attempt && currentKey.current === key;
    try {
      const stored = await inAuthStorage(readStoredSession);
      if (!isCurrent()) return false;
      const saved = stored?.accessToken;
      const savedRefreshToken = stored?.refreshToken;
      if (!saved && !savedRefreshToken) {
        return false;
      }
      if (saved) {
        try {
          const me = await api.me(saved);
          if (!isCurrent()) return false;
          commitSession({token: saved, user: me});
          return true;
        } catch (err) {
          if (!isCurrent() || !(err instanceof ApiError && err.isAuth)) {
            return false;
          }
        }
      }
      if (!savedRefreshToken) {
        return false;
      }
      const refreshed = await api.refresh(savedRefreshToken);
      return await persistSession(refreshed, isCurrent, savedRefreshToken);
    } catch (err) {
      if (err instanceof ApiError && err.isAuth) {
        await inAuthStorage(async () => {
          if (isCurrent()) await clearStoredSession();
        });
      }
      return false;
    } finally {
      restoringRef.current = false;
    }
  }, [commitSession, persistSession, token]);

  const setUser = useCallback(
    (next: User, key: object) => {
      if (!isCurrentSession(key)) return;
      setSession(current =>
        current?.key === key && current.user.id === next.id
          ? {...current, user: next}
          : current,
      );
    },
    [isCurrentSession],
  );

  const value = useMemo(
    () => ({
      token,
      user,
      sessionKey,
      isCurrentSession,
      loading,
      error,
      login,
      googleLogin,
      logout,
      restore,
      setUser,
    }),
    [
      token,
      user,
      sessionKey,
      isCurrentSession,
      loading,
      error,
      login,
      googleLogin,
      logout,
      restore,
      setUser,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return value;
}
