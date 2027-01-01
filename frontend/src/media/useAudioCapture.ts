import { useCallback, useEffect, useRef, useState } from "react";
import { BACKEND_LIMITS } from "../config/constants";
import type { MediaPermissionState } from "./useCameraCapture";
import { encodeMonoWav16k } from "./wavEncoder";

export function useAudioCapture(consented: boolean) {
  const streamRef = useRef<MediaStream | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const [permission, setPermission] = useState<MediaPermissionState>("idle");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isRecording, setIsRecording] = useState(false);
  const [level, setLevel] = useState(0);

  const stopStream = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => undefined);
      audioCtxRef.current = null;
    }
    setIsRecording(false);
    setLevel(0);
    setPermission((prev) => (prev === "denied" || prev === "unavailable" ? prev : "idle"));
  }, []);

  useEffect(() => {
    if (!consented) {
      stopStream();
    }
  }, [consented, stopStream]);

  useEffect(() => {
    return () => {
      stopStream();
    };
  }, [stopStream]);

  const requestMicrophone = useCallback(async (): Promise<boolean> => {
    if (!consented) {
      setErrorMessage("Microphone consent is not enabled.");
      return false;
    }
    if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function") {
      setPermission("unavailable");
      setErrorMessage("Microphone capture is not supported in this browser.");
      return false;
    }
    setPermission("requesting");
    setErrorMessage(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
        video: false,
      });
      streamRef.current = stream;
      setPermission("ready");
      return true;
    } catch (err) {
      const name = err instanceof DOMException ? err.name : "";
      if (name === "NotAllowedError" || name === "PermissionDeniedError") {
        setPermission("denied");
        setErrorMessage("Microphone permission was denied. You can still check in with camera or text.");
      } else {
        setPermission("unavailable");
        setErrorMessage("No usable microphone was found.");
      }
      return false;
    }
  }, [consented]);

  const recordWav = useCallback(async (): Promise<File | null> => {
    if (!consented || !streamRef.current) {
      return null;
    }

    const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
    if (!AudioCtx) {
      setErrorMessage("Web Audio API is unavailable in this browser.");
      return null;
    }

    const ctx = new AudioCtx();
    audioCtxRef.current = ctx;
    const source = ctx.createMediaStreamSource(streamRef.current);
    const processor = ctx.createScriptProcessor(4096, 1, 1);
    const chunks: Float32Array[] = [];
    let totalSamples = 0;

    setIsRecording(true);
    processor.onaudioprocess = (event) => {
      const input = event.inputBuffer.getChannelData(0);
      chunks.push(new Float32Array(input));
      totalSamples += input.length;
      let sum = 0;
      for (let i = 0; i < input.length; i++) {
        sum += input[i] * input[i];
      }
      const rms = Math.sqrt(sum / Math.max(1, input.length));
      setLevel(Math.min(1, rms * 5));
    };

    source.connect(processor);
    processor.connect(ctx.destination);

    try {
      await new Promise((r) => setTimeout(r, BACKEND_LIMITS.maxAudioSeconds * 1000));
      const merged = new Float32Array(totalSamples);
      let offset = 0;
      for (const chunk of chunks) {
        merged.set(chunk, offset);
        offset += chunk.length;
      }
      const wavBlob = encodeMonoWav16k(merged, ctx.sampleRate);
      if (wavBlob.size > BACKEND_LIMITS.maxAudioBytes) {
        setErrorMessage("Recorded WAV exceeded the 200 KB backend limit.");
        return null;
      }
      return new File([wavBlob], "checkin.wav", { type: "audio/wav" });
    } finally {
      source.disconnect();
      processor.disconnect();
      ctx.close().catch(() => undefined);
      audioCtxRef.current = null;
      setIsRecording(false);
      setLevel(0);
    }
  }, [consented]);

  return {
    permission,
    errorMessage,
    isRecording,
    level,
    requestMicrophone,
    recordWav,
    stopStream,
  };
}
