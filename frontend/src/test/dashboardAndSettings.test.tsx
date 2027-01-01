import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { resetDevMockState } from "../api/devMockTransport";
import { InterventionProvider } from "../state/InterventionContext";
import { SessionProvider } from "../state/SessionContext";

describe("Dashboard & Settings (Consent, Export, Delete)", () => {
  beforeEach(() => {
    vi.stubEnv("VITE_USE_MOCK_API", "true");
    resetDevMockState();
    sessionStorage.setItem(
      "aura.session.v1",
      JSON.stringify({
        userId: "usr_sim_dash",
        token: "mock-jwt-usr_sim_dash",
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

  it("renders dashboard empty state cleanly", async () => {
    render(
      <SessionProvider>
        <InterventionProvider>
          <MemoryRouter initialEntries={["/dashboard"]}>
            <AppRoutes />
          </MemoryRouter>
        </InterventionProvider>
      </SessionProvider>,
    );

    expect(await screen.findByRole("heading", { name: /insights & history/i })).toBeInTheDocument();
    expect(await screen.findByText(/no genuine \(non-simulated\) check-ins recorded/i)).toBeInTheDocument();
  });

  it("deletes all user data and clears sessionStorage", async () => {
    const user = userEvent.setup();
    render(
      <SessionProvider>
        <InterventionProvider>
          <MemoryRouter initialEntries={["/settings"]}>
            <AppRoutes />
          </MemoryRouter>
        </InterventionProvider>
      </SessionProvider>,
    );

    await user.click(await screen.findByRole("button", { name: /delete all my data/i }));
    await user.click(await screen.findByRole("button", { name: /yes, delete everything/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /check in with your mood/i })).toBeInTheDocument();
    });
    expect(sessionStorage.getItem("aura.session.v1")).toBeNull();
  });
});
