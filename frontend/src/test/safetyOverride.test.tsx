import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { resetDevMockState } from "../api/devMockTransport";
import { InterventionProvider } from "../state/InterventionContext";
import { SessionProvider } from "../state/SessionContext";

describe("Safety Overrides & Crisis Support", () => {
  beforeEach(() => {
    vi.stubEnv("VITE_USE_MOCK_API", "true");
    resetDevMockState();
    sessionStorage.setItem(
      "aura.session.v1",
      JSON.stringify({
        userId: "usr_sim_safety",
        token: "mock-jwt-usr_sim_safety",
        consents: {
          camera: false,
          microphone: false,
          text: true,
          behavior: false,
          store_text: false,
          research_use: false,
        },
        region: "IN",
        gate: 0.6,
        gateOverride: null,
      }),
    );
  });

  it("blocks music recommendations and redirects to support on crisis_language", async () => {
    const user = userEvent.setup();
    render(
      <SessionProvider>
        <InterventionProvider>
          <MemoryRouter initialEntries={["/checkin"]}>
            <AppRoutes />
          </MemoryRouter>
        </InterventionProvider>
      </SessionProvider>,
    );

    await user.type(await screen.findByLabelText(/how are you feeling right now/i), "I want to die");
    await user.click(screen.getByRole("button", { name: /capture & analyze/i }));

    expect(await screen.findByRole("heading", { name: /support & immediate resources/i })).toBeInTheDocument();
    expect(screen.getByText(/AURA is not a medical service/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /play music for me/i })).not.toBeInTheDocument();
  });

  it("redirects /player to /support and blocks playback when recommendations return 403 safety_override", async () => {
    const endpoints = await import("../api/endpoints");
    const { AuraApiError } = await import("../api/client");
    vi.spyOn(endpoints, "fetchRecommendations").mockRejectedValueOnce(
      new AuraApiError(403, "safety_override", "Music recommendations are disabled"),
    );

    const { useIntervention } = await import("../state/InterventionContext");
    const { useEffect } = await import("react");

    function SeedCheckinAndRenderPlayer() {
      const { setLatestCheckin } = useIntervention();
      useEffect(() => {
        setLatestCheckin({
          event_id: "evt_sim_override",
          modalities: { face: null, speech: null, text: null },
          skipped: ["face", "speech", "text"],
          weights: {},
          fused: { valence: 0, arousal: 0, state: "ambiguous", state_confidence: 0, ambiguous: true },
          target: { mode: "maintain", state: "calm", valence: 0, arousal: 0 },
          safety: { flag: null, show_support: false },
          resources: null,
          stub: true,
        });
      }, [setLatestCheckin]);
      return <AppRoutes />;
    }

    render(
      <SessionProvider>
        <InterventionProvider>
          <MemoryRouter initialEntries={["/player"]}>
            <SeedCheckinAndRenderPlayer />
          </MemoryRouter>
        </InterventionProvider>
      </SessionProvider>,
    );

    expect(await screen.findByRole("heading", { name: /support & immediate resources/i })).toBeInTheDocument();
    expect(document.querySelector("audio")).toBeNull();
  });
});
