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
      .mockResolvedValue(fakeStream);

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

    // Regression check: the visible <video> element must have srcObject attached (not a black unattached element)
    const videoEl = screen.getByLabelText("Camera preview") as HTMLVideoElement;
    expect(videoEl.srcObject).toBe(fakeStream);
    expect(videoEl.autoplay).toBe(true);
    expect(videoEl.muted).toBe(true);
    expect(videoEl.playsInline).toBe(true);

    // Clicking Stop Camera stops tracks and clears video.srcObject
    await user.click(screen.getByRole("button", { name: /stop camera/i }));
    expect(stopTrack).toHaveBeenCalledTimes(1);
    expect(videoEl.srcObject).toBeNull();

    // Re-enabling and unmounting also stops tracks cleanly
    await user.click(screen.getByRole("button", { name: /enable camera preview/i }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /stop camera/i })).toBeInTheDocument();
    });

    unmount();
    expect(stopTrack).toHaveBeenCalledTimes(2);
  });

  it("records a 3s 16 kHz mono WAV on Capture & Analyze even in mock mode and stops mic tracks", async () => {
    const user = userEvent.setup();
    seedSession({
      camera: false,
      microphone: true,
      text: false,
      behavior: false,
      store_text: false,
      research_use: false,
    });

    const stopMicTrack = vi.fn();
    const fakeMicStream = { getTracks: () => [{ stop: stopMicTrack }] };
    Object.defineProperty(navigator, "mediaDevices", {
      value: { getUserMedia: vi.fn().mockResolvedValue(fakeMicStream) },
      configurable: true,
    });

    const resumeSpy = vi.fn().mockResolvedValue(undefined);
    const closeSpy = vi.fn().mockResolvedValue(undefined);
    const fakeProcessor: {
      onaudioprocess: ((ev: { inputBuffer: { getChannelData: () => Float32Array } }) => void) | null;
      connect: () => void;
      disconnect: () => void;
    } = {
      onaudioprocess: null,
      connect: vi.fn(),
      disconnect: vi.fn(),
    };

    class FakeAudioContext {
      sampleRate = 48000;
      state = "suspended";
      destination = {};
      resume = resumeSpy;
      close = closeSpy;
      createMediaStreamSource = () => ({ connect: vi.fn(), disconnect: vi.fn() });
      createScriptProcessor = () => fakeProcessor;
      createGain = () => ({ gain: { value: 1 }, connect: vi.fn(), disconnect: vi.fn() });
    }
    vi.stubGlobal("AudioContext", FakeAudioContext);

    renderAt("/checkin");

    await user.click(await screen.findByRole("button", { name: /enable microphone/i }));
    await waitFor(() => {
      expect(screen.getByRole("button", { name: /stop mic/i })).toBeInTheDocument();
    });

    // Trigger Capture & Analyze -> starts 3s recording & shows REC
    await user.click(screen.getByRole("button", { name: /capture & analyze/i }));

    expect(await screen.findByText(/recording 3s mono wav/i)).toBeInTheDocument();
    expect(screen.getByText("REC")).toBeInTheDocument();
    expect(resumeSpy).toHaveBeenCalledTimes(1);

    // Feed audio samples into ScriptProcessor callback while recording
    fakeProcessor.onaudioprocess?.({
      inputBuffer: { getChannelData: () => new Float32Array(4096).fill(0.25) },
    });

    // Wait for 3s recording to finish and navigate to /result
    expect(await screen.findByRole("heading", { name: /check-in result/i }, { timeout: 6000 })).toBeInTheDocument();
    expect(stopMicTrack).toHaveBeenCalled();
    expect(closeSpy).toHaveBeenCalled();
  }, 10000);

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

  it("submits self-report slider valence/arousal in FormData payload", async () => {
    const user = userEvent.setup();
    seedSession();
    const endpoints = await import("../api/endpoints");
    const submitSpy = vi.spyOn(endpoints, "submitCheckin");

    renderAt("/checkin");

    await user.type(await screen.findByLabelText(/how are you feeling right now/i), "steady focus");
    await user.click(screen.getByRole("checkbox", { name: /include self-report/i }));

    const [valenceSlider, arousalSlider] = screen.getAllByRole("slider");
    await user.click(valenceSlider);
    // fireEvent/input change for range sliders
    const { fireEvent } = await import("@testing-library/react");
    fireEvent.change(valenceSlider, { target: { value: "0.45" } });
    fireEvent.change(arousalSlider, { target: { value: "-0.25" } });

    await user.click(screen.getByRole("button", { name: /capture & analyze/i }));

    expect(await screen.findByRole("heading", { name: /check-in result/i })).toBeInTheDocument();
    expect(submitSpy).toHaveBeenCalledTimes(1);
    const formData = submitSpy.mock.calls[0][1];
    expect(formData.get("self_report")).toBe(JSON.stringify({ valence: 0.45, arousal: -0.25 }));
  });

  it("enforces consent revocation from Settings so camera/mic are not mounted on Check-in", async () => {
    const user = userEvent.setup();
    seedSession({
      camera: true,
      microphone: true,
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

    renderAt("/settings");

    await user.click(await screen.findByRole("checkbox", { name: /camera/i }));
    await user.click(screen.getByRole("checkbox", { name: /microphone/i }));
    await user.click(screen.getByRole("button", { name: /save consents/i }));
    expect(await screen.findByText(/revocations take effect immediately/i)).toBeInTheDocument();

    await user.click(screen.getByRole("link", { name: /check in/i }));
    expect(await screen.findByLabelText(/how are you feeling right now/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /enable camera/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /enable microphone/i })).not.toBeInTheDocument();
    expect(getUserMediaSpy).not.toHaveBeenCalled();
  });
});
