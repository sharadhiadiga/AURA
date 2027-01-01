import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { resetDevMockState } from "../api/devMockTransport";
import { InterventionProvider } from "../state/InterventionContext";
import { SessionProvider } from "../state/SessionContext";

function renderApp(initialEntries: string[] = ["/welcome"]) {
  return render(
    <SessionProvider>
      <InterventionProvider>
        <MemoryRouter initialEntries={initialEntries}>
          <AppRoutes />
        </MemoryRouter>
      </InterventionProvider>
    </SessionProvider>,
  );
}

describe("Onboarding, Auth & Home (Batch A)", () => {
  beforeEach(() => {
    vi.stubEnv("VITE_USE_MOCK_API", "true");
    resetDevMockState();
  });

  it("enforces 18+ confirmation and non-clinical framing before consent", async () => {
    const user = userEvent.setup();
    renderApp(["/welcome"]);

    expect(screen.getAllByText(/not a medical device/i).length).toBeGreaterThanOrEqual(1);
    const continueBtn = screen.getByRole("button", { name: /continue to sensor consent/i });
    expect(continueBtn).toBeDisabled();

    await user.click(screen.getByRole("checkbox"));
    expect(continueBtn).toBeEnabled();

    await user.click(continueBtn);
    expect(await screen.findByRole("heading", { name: /choose what aura can use/i })).toBeInTheDocument();
  });

  it("completes consent onboarding via POST /v1/auth/start and lands on Home", async () => {
    const user = userEvent.setup();
    renderApp(["/welcome"]);

    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: /continue to sensor consent/i }));

    await user.click(await screen.findByRole("button", { name: /confirm & start aura/i }));

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: /ready for a 3-second check-in/i })).toBeInTheDocument();
    });
    expect(sessionStorage.getItem("aura.session.v1")).toContain("usr_sim_");
    expect(localStorage.getItem("aura.session.v1")).toBeNull();
  });
});
