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
});
