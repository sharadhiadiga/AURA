import { createContext, useCallback, useContext, useState, type ReactNode } from "react";
import type {
  CheckinResponse,
  InterventionCompleteResponse,
  RecommendedTrack,
  SupportResourcesOutput,
  TargetOutput,
} from "../types/api";

export interface ActiveIntervention {
  interventionId: string;
  preEvent: CheckinResponse;
  track: RecommendedTrack;
  target: TargetOutput;
}

export interface InterventionSummaryData {
  preEvent: CheckinResponse;
  postEvent: CheckinResponse;
  track: RecommendedTrack;
  target: TargetOutput;
  completion: InterventionCompleteResponse;
}

interface InterventionContextValue {
  sessionId: string;
  latestCheckin: CheckinResponse | null;
  activeIntervention: ActiveIntervention | null;
  latestSummary: InterventionSummaryData | null;
  crisisResources: SupportResourcesOutput | null;
  persistentNegativeActive: boolean;
  persistentNegativeResources: SupportResourcesOutput | null;
  setLatestCheckin: (res: CheckinResponse | null) => void;
  setActiveIntervention: (data: ActiveIntervention | null) => void;
  setLatestSummary: (data: InterventionSummaryData | null) => void;
  triggerCrisisSupport: (resources: SupportResourcesOutput | null) => void;
  dismissPersistentNegative: () => void;
  resetAllFlowState: () => void;
}

const InterventionContext = createContext<InterventionContextValue | null>(null);

function makeSessionId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `ses_${crypto.randomUUID().replace(/-/g, "").slice(0, 16)}`;
  }
  return `ses_${Date.now().toString(36)}`;
}

export function InterventionProvider({ children }: { children: ReactNode }) {
  const [sessionId, setSessionId] = useState<string>(() => makeSessionId());
  const [latestCheckin, setLatestCheckinState] = useState<CheckinResponse | null>(null);
  const [activeIntervention, setActiveIntervention] = useState<ActiveIntervention | null>(null);
  const [latestSummary, setLatestSummary] = useState<InterventionSummaryData | null>(null);
  const [crisisResources, setCrisisResources] = useState<SupportResourcesOutput | null>(null);
  const [persistentNegativeActive, setPersistentNegativeActive] = useState(false);
  const [persistentNegativeResources, setPersistentNegativeResources] =
    useState<SupportResourcesOutput | null>(null);

  const setLatestCheckin = useCallback((res: CheckinResponse | null) => {
    setLatestCheckinState(res);
    if (res?.safety.flag === "crisis_language") {
      setCrisisResources(res.resources ?? null);
      setActiveIntervention(null);
    } else if (res?.safety.flag === "persistent_negative") {
      setPersistentNegativeActive(true);
      setPersistentNegativeResources(res.resources ?? null);
    }
  }, []);

  const triggerCrisisSupport = useCallback((resources: SupportResourcesOutput | null) => {
    setCrisisResources(resources);
    setActiveIntervention(null);
  }, []);

  const dismissPersistentNegative = useCallback(() => {
    setPersistentNegativeActive(false);
  }, []);

  const resetAllFlowState = useCallback(() => {
    setSessionId(makeSessionId());
    setLatestCheckinState(null);
    setActiveIntervention(null);
    setLatestSummary(null);
    setCrisisResources(null);
    setPersistentNegativeActive(false);
    setPersistentNegativeResources(null);
  }, []);

  return (
    <InterventionContext.Provider
      value={{
        sessionId,
        latestCheckin,
        activeIntervention,
        latestSummary,
        crisisResources,
        persistentNegativeActive,
        persistentNegativeResources,
        setLatestCheckin,
        setActiveIntervention,
        setLatestSummary,
        triggerCrisisSupport,
        dismissPersistentNegative,
        resetAllFlowState,
      }}
    >
      {children}
    </InterventionContext.Provider>
  );
}

export function useIntervention(): InterventionContextValue {
  const ctx = useContext(InterventionContext);
  if (!ctx) {
    throw new Error("useIntervention must be used inside InterventionProvider");
  }
  return ctx;
}
