import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import {
  deleteAccount,
  fetchHistory,
  startAuth,
  updateConsents as apiUpdateConsents,
  updateSettings as apiUpdateSettings,
} from "../api/endpoints";
import { GATE_LIMITS } from "../config/constants";
import type { ConsentsPayload } from "../types/api";

const SESSION_STORAGE_KEY = "aura.session.v1";

export interface SessionData {
  userId: string;
  token: string;
  consents: ConsentsPayload;
  region: string;
  gate: number;
  gateOverride: number | null;
}

interface SessionContextValue {
  session: SessionData | null;
  isValidating: boolean;
  startSession: (ageConfirmed: boolean, consents: ConsentsPayload) => Promise<void>;
  updateConsents: (next: ConsentsPayload) => Promise<void>;
  updateSettings: (payload: { region?: string | null; gate_override?: number | null }) => Promise<void>;
  deleteMyData: () => Promise<void>;
  clearSession: () => void;
}

const SessionContext = createContext<SessionContextValue | null>(null);

function readStoredSession(): SessionData | null {
  try {
    const raw = sessionStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<SessionData>;
    if (!parsed.userId || !parsed.token || !parsed.consents) {
      return null;
    }
    return {
      userId: parsed.userId,
      token: parsed.token,
      consents: parsed.consents,
      region: parsed.region || "GLOBAL",
      gate: typeof parsed.gate === "number" ? parsed.gate : GATE_LIMITS.default,
      gateOverride: typeof parsed.gateOverride === "number" ? parsed.gateOverride : null,
    };
  } catch {
    return null;
  }
}

function writeStoredSession(data: SessionData | null): void {
  try {
    if (!data) {
      sessionStorage.removeItem(SESSION_STORAGE_KEY);
    } else {
      sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(data));
    }
  } catch {
    // Ignore storage quota errors
  }
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<SessionData | null>(() => readStoredSession());
  const [isValidating, setIsValidating] = useState<boolean>(() => Boolean(readStoredSession()));

  const clearSession = useCallback(() => {
    setSession(null);
    writeStoredSession(null);
  }, []);

  useEffect(() => {
    const initial = readStoredSession();
    if (!initial) {
      setIsValidating(false);
      return;
    }
    let cancelled = false;
    fetchHistory(initial.token, { limit: 1 }, () => {
      if (!cancelled) {
        clearSession();
      }
    })
      .catch(() => {
        // Network offline errors do not log the user out; 401 is handled via onUnauthorized
      })
      .finally(() => {
        if (!cancelled) setIsValidating(false);
      });
    return () => {
      cancelled = true;
    };
  }, [clearSession]);

  const startSession = useCallback(async (ageConfirmed: boolean, consents: ConsentsPayload) => {
    const res = await startAuth({
      age_confirmed_18_plus: ageConfirmed,
      consents,
    });
    const next: SessionData = {
      userId: res.user_id,
      token: res.token,
      consents: { ...consents },
      region: "GLOBAL",
      gate: GATE_LIMITS.default,
      gateOverride: null,
    };
    setSession(next);
    writeStoredSession(next);
  }, []);

  const updateConsents = useCallback(
    async (nextConsents: ConsentsPayload) => {
      if (!session) return;
      const updated = await apiUpdateConsents(session.token, nextConsents, clearSession);
      const nextSession: SessionData = { ...session, consents: updated };
      setSession(nextSession);
      writeStoredSession(nextSession);
    },
    [session, clearSession],
  );

  const updateSettings = useCallback(
    async (payload: { region?: string | null; gate_override?: number | null }) => {
      if (!session) return;
      const updated = await apiUpdateSettings(session.token, payload, clearSession);
      const nextSession: SessionData = {
        ...session,
        region: updated.region,
        gate: updated.gate,
        gateOverride:
          "gate_override" in payload ? (payload.gate_override ?? null) : session.gateOverride,
      };
      setSession(nextSession);
      writeStoredSession(nextSession);
    },
    [session, clearSession],
  );

  const deleteMyData = useCallback(async () => {
    if (!session) {
      clearSession();
      return;
    }
    try {
      await deleteAccount(session.token, clearSession);
    } finally {
      clearSession();
    }
  }, [session, clearSession]);

  return (
    <SessionContext.Provider
      value={{
        session,
        isValidating,
        startSession,
        updateConsents,
        updateSettings,
        deleteMyData,
        clearSession,
      }}
    >
      {children}
    </SessionContext.Provider>
  );
}

export function useSession(): SessionContextValue {
  const ctx = useContext(SessionContext);
  if (!ctx) {
    throw new Error("useSession must be used inside SessionProvider");
  }
  return ctx;
}
