import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { resetDevMockState } from "../api/devMockTransport";
import { InterventionProvider } from "../state/InterventionContext";
import { SessionProvider } from "../state/SessionContext";

describe("Full Simulated Intervention Loop & Unavailable Audio", () => {
  beforeEach(() => {
    vi.stubEnv("VITE_USE_MOCK_API", "true");
    resetDevMockState();
    sessionStorage.setItem(
      "aura.session.v1",
      JSON.stringify({
        userId: "usr_sim_loop",
        token: "mock-jwt-usr_sim_loop",
        consents: {
          camera: false,
          microphone: false,
          text: true,
          behavior: false,
          store_text: false,
          research_use: false,
        },
        region: "GLOBAL",
        gate: 0.6,
        gateOverride: null,
      }),
    );
  });

  it("handles simulated tracks without fake audio and completes post-check-in summary", async () => {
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

    await user.type(await screen.findByLabelText(/how are you feeling right now/i), "feeling stressed");
    await user.click(screen.getByRole("button", { name: /capture & analyze/i }));

    expect(await screen.findByRole("heading", { name: /check-in result/i })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /play music for me/i }));

    expect(await screen.findByText(/SIMULATED TRACK — AUDIO UNAVAILABLE/i)).toBeInTheDocument();
    expect(document.querySelector("audio")).toBeNull();

    await user.click(screen.getByRole("button", { name: /continue to post-check-in/i }));
    expect(await screen.findByRole("heading", { name: /post-check-in & rating/i })).toBeInTheDocument();

    await user.type(screen.getByLabelText(/how are you feeling right now/i), "much calmer now");
    await user.click(screen.getByRole("button", { name: /submit post-check-in & rating/i }));

    expect(await screen.findByRole("heading", { name: /intervention summary/i })).toBeInTheDocument();
    expect(screen.getByText(/SIMULATED INTERVENTION SUMMARY/i)).toBeInTheDocument();
  });
});
