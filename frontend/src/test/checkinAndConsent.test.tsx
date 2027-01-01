import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import { resetDevMockState } from "../api/devMockTransport";
import { InterventionProvider } from "../state/InterventionContext";
import { SessionProvider } from "../state/SessionContext";

function seedSession(consents = {
  camera: false,
  microphone: false,
  text: true,
  behavior: false,
  store_text: false,
  research_use: false,
}) {
  sessionStorage.setItem(
    "aura.session.v1",
    JSON.stringify({
      userId: "usr_sim_test",
      token: "mock-jwt-usr_sim_test",
      consents,
      region: "GLOBAL",
      gate: 0.6,
      gateOverride: null,
    }),
  );
}

function renderAt(path: string) {
  return render(
    <SessionProvider>
      <InterventionProvider>
        <MemoryRouter initialEntries={[path]}>
          <AppRoutes />
        </MemoryRouter>
      </InterventionProvider>
    </SessionProvider>,
  );
}

describe("Check-in Consent, Media Teardown & Error Handling", () => {
  beforeEach(() => {
    vi.stubEnv("VITE_USE_MOCK_API", "true");
    resetDevMockState();
  });

  it("does not render camera or microphone controls when unconsented", async () => {
    seedSession({
      camera: false,
      microphone: false,
      text: true,
      behavior: false,
      store_text: false,
      research_use: false,
    });
    const getUserMediaSpy = vi.fn();
    Object.defineProperty(navigator, "mediaDevices", {
      value: { getUserMedia: getUserMediaSpy },
      configurable: true,
    });

    renderAt("/checkin");

    expect(await screen.findByLabelText(/how are you feeling right now/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /enable camera/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /enable microphone/i })).not.toBeInTheDocument();
    expect(screen.getByLabelText(/how are you feeling right now/i)).toBeInTheDocument();
    expect(getUserMediaSpy).not.toHaveBeenCalled();
  });

  it("handles permission-denied camera gracefully and stops tracks on unmount", async () => {
    const user = userEvent.setup();
    seedSession({
      camera: true,
      microphone: false,
      text: true,
      behavior: false,
      store_text: false,
      research_use: false,
    });

    const stopTrack = vi.fn();
    const fakeStream = { getTracks: () => [{ stop: stopTrack }] };
    const getUserMediaMock = vi
      .fn()
      .mockRejectedValueOnce(new DOMException("Denied", "NotAllowedError"))
      .mockResolvedValueOnce(fakeStream);

    Object.defineProperty(navigator, "mediaDevices", {
      value: { getUserMedia: getUserMediaMock },
      configurable: true,
    });

    const { unmount } = renderAt("/checkin");

    await user.click(await screen.findByRole("button", { name: /enable camera preview/i }));
    expect(await screen.findByText(/camera permission was denied/i)).toBeInTheDocument();

    await user.click(await screen.findByRole("button", { name: /enable camera preview/i }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /stop camera/i })).toBeInTheDocument();
    });

    unmount();
    expect(stopTrack).toHaveBeenCalledTimes(1);
  });

  it("never stores raw check-in text in sessionStorage or localStorage", async () => {
    const user = userEvent.setup();
    seedSession();
    renderAt("/checkin");

    const secretNote = "very private feeling about work deadlines";
    await user.type(await screen.findByLabelText(/how are you feeling right now/i), secretNote);
    await user.click(screen.getByRole("button", { name: /capture & analyze/i }));

    expect(await screen.findByRole("heading", { name: /check-in result/i })).toBeInTheDocument();
    expect(screen.getByText(/SIMULATED PREDICTION/i)).toBeInTheDocument();
    expect(sessionStorage.getItem("aura.session.v1")).not.toContain(secretNote);
    expect(localStorage.length).toBe(0);
  });
});
