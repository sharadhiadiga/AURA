import { useCallback, useEffect, useRef, useState } from "react";
import { BACKEND_LIMITS } from "../config/constants";

export type MediaPermissionState = "idle" | "requesting" | "ready" | "denied" | "unavailable";

async function attachAndPlayVideo(video: HTMLVideoElement, stream: MediaStream): Promise<void> {
  if (video.srcObject !== stream) {
    video.srcObject = stream;
  }
  if (video.readyState < 1) {
    await new Promise<void>((resolve) => {
      const onLoaded = () => {
        video.removeEventListener("loadedmetadata", onLoaded);
        resolve();
      };
      video.addEventListener("loadedmetadata", onLoaded);
      // Fallback in case loadedmetadata already fired or is not emitted in jsdom
      window.setTimeout(() => {
        video.removeEventListener("loadedmetadata", onLoaded);
        resolve();
      }, 150);
    });
  }
  try {
    await video.play();
  } catch {
    // Ignore autoplay/jsdom play() restrictions when stream is attached
  }
}

export function useCameraCapture(consented: boolean) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [permission, setPermission] = useState<MediaPermissionState>("idle");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isCapturing, setIsCapturing] = useState(false);

  const stopStream = useCallback(() => {
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null;
    }
    setIsCapturing(false);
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

  // Ensure stream stays attached and playing whenever permission transitions to "ready"
  useEffect(() => {
    if (permission === "ready" && streamRef.current && videoRef.current) {
      void attachAndPlayVideo(videoRef.current, streamRef.current);
    }
  }, [permission]);

  const requestCamera = useCallback(async (): Promise<boolean> => {
    if (!consented) {
      setErrorMessage("Camera consent is not enabled.");
      return false;
    }
    if (!navigator.mediaDevices || typeof navigator.mediaDevices.getUserMedia !== "function") {
      setPermission("unavailable");
      setErrorMessage("Camera capture is not supported in this browser.");
      return false;
    }

    // Clean up any existing stream before requesting a new one
    if (streamRef.current) {
      streamRef.current.getTracks().forEach((track) => track.stop());
      streamRef.current = null;
    }

    setPermission("requesting");
    setErrorMessage(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { width: { ideal: 640 }, height: { ideal: 480 }, facingMode: "user" },
        audio: false,
      });
      streamRef.current = stream;

      stream.getTracks().forEach((track) => {
        track.onended = () => {
          if (streamRef.current === stream) {
            streamRef.current = null;
            if (videoRef.current) {
              videoRef.current.srcObject = null;
            }
            setIsCapturing(false);
            setPermission("idle");
          }
        };
      });

      if (videoRef.current) {
        await attachAndPlayVideo(videoRef.current, stream);
      }
      setPermission("ready");
      return true;
    } catch (err) {
      const name = err instanceof DOMException ? err.name : "";
      if (name === "NotAllowedError" || name === "PermissionDeniedError") {
        setPermission("denied");
        setErrorMessage("Camera permission was denied. You can still check in using microphone or text.");
      } else {
        setPermission("unavailable");
        setErrorMessage("No usable camera was found.");
      }
      return false;
    }
  }, [consented]);

  const captureFrames = useCallback(
    async (count = 4): Promise<File[]> => {
      if (!consented || !streamRef.current || !videoRef.current) {
        return [];
      }
      const targetCount = Math.max(1, Math.min(BACKEND_LIMITS.maxFrames, count));
      const canvas = document.createElement("canvas");
      canvas.width = BACKEND_LIMITS.frameDimensionPx;
      canvas.height = BACKEND_LIMITS.frameDimensionPx;
      const ctx = canvas.getContext("2d");
      if (!ctx) return [];

      setIsCapturing(true);
      const files: File[] = [];
      try {
        for (let i = 0; i < targetCount; i++) {
          if (!streamRef.current) break;
          ctx.drawImage(videoRef.current, 0, 0, canvas.width, canvas.height);

          let blob = await canvasToJpeg(canvas, BACKEND_LIMITS.jpegQuality);
          if (blob && blob.size > BACKEND_LIMITS.maxFrameBytes) {
            blob = await canvasToJpeg(canvas, 0.55);
          }
          if (blob && blob.size > 0 && blob.size <= BACKEND_LIMITS.maxFrameBytes) {
            files.push(new File([blob], `frame_${i}.jpg`, { type: "image/jpeg" }));
          }
          if (i < targetCount - 1) {
            await new Promise((r) => setTimeout(r, BACKEND_LIMITS.frameIntervalMs));
          }
        }
      } finally {
        setIsCapturing(false);
      }
      return files;
    },
    [consented],
  );

  return {
    videoRef,
    permission,
    errorMessage,
    isCapturing,
    requestCamera,
    captureFrames,
    stopStream,
  };
}

function canvasToJpeg(canvas: HTMLCanvasElement, quality: number): Promise<Blob | null> {
  return new Promise((resolve) => {
    canvas.toBlob((blob) => resolve(blob), "image/jpeg", quality);
  });
}
