import { act, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AuraApiError, apiRequest, isDevMockEnabled } from "../api/client";
import { BoxBreathingTimer } from "../components/intervention/BoxBreathingTimer";

describe("Mock-mode isolation & BoxBreathingTimer lifecycle", () => {
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllEnvs();
  });

  it("keeps mock mode disabled when VITE_USE_MOCK_API is false and never falls back to mock on network error", async () => {
    vi.stubEnv("VITE_USE_MOCK_API", "false");
    expect(isDevMockEnabled()).toBe(false);

    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    await expect(apiRequest("/v1/history")).rejects.toMatchObject({
      name: "AuraApiError",
      status: 0,
      code: "network_unreachable",
      isNetworkError: true,
    } satisfies Partial<AuraApiError>);
  });

  it("runs 4-4-4-4 box breathing phases and cleans up interval on stop and unmount", () => {
    vi.useFakeTimers();
    const clearIntervalSpy = vi.spyOn(window, "clearInterval");

    const { unmount } = render(<BoxBreathingTimer />);

    expect(screen.getByText("Ready")).toBeInTheDocument();
    act(() => {
      screen.getByRole("button", { name: /start box breathing/i }).click();
    });

    expect(screen.getByText("Inhale")).toBeInTheDocument();
    expect(screen.getByText("4s")).toBeInTheDocument();

    act(() => {
      vi.advanceTimersByTime(4000);
    });
    expect(screen.getByText("Hold")).toBeInTheDocument();

    act(() => {
      screen.getByRole("button", { name: /stop breathing guide/i }).click();
    });
    expect(screen.getByText("Ready")).toBeInTheDocument();
    expect(clearIntervalSpy).toHaveBeenCalled();

    // Start again and unmount to verify cleanup on unmount
    act(() => {
      screen.getByRole("button", { name: /start box breathing/i }).click();
    });
    const callsBeforeUnmount = clearIntervalSpy.mock.calls.length;
    unmount();
    expect(clearIntervalSpy.mock.calls.length).toBeGreaterThan(callsBeforeUnmount);
  });
});
