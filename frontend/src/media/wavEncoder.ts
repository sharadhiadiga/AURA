import { BACKEND_LIMITS } from "../config/constants";

/**
 * Resample mono Float32 samples to targetSampleRate via linear interpolation,
 * clamp to [-1, 1], trim to maxAudioSeconds, and encode as 16-bit PCM WAV.
 */
export function encodeMonoWav16k(
  samples: Float32Array,
  inputSampleRate: number,
  targetSampleRate = BACKEND_LIMITS.targetSampleRate,
  maxSeconds = BACKEND_LIMITS.maxAudioSeconds,
): Blob {
  if (!Number.isFinite(inputSampleRate) || inputSampleRate <= 0) {
    throw new Error("Invalid input sample rate");
  }

  const maxInputSamples = Math.min(samples.length, Math.floor(inputSampleRate * maxSeconds));
  const ratio = inputSampleRate / targetSampleRate;
  const targetLength = Math.max(1, Math.min(targetSampleRate * maxSeconds, Math.round(maxInputSamples / ratio)));
  const resampled = new Float32Array(targetLength);

  for (let i = 0; i < targetLength; i++) {
    const srcPos = i * ratio;
    const idx0 = Math.floor(srcPos);
    const idx1 = Math.min(maxInputSamples - 1, idx0 + 1);
    const frac = srcPos - idx0;
    const s0 = samples[idx0] ?? 0;
    const s1 = samples[idx1] ?? s0;
    resampled[i] = s0 + (s1 - s0) * frac;
  }

  const dataBytes = resampled.length * 2;
  const buffer = new ArrayBuffer(44 + dataBytes);
  const view = new DataView(buffer);

  writeAscii(view, 0, "RIFF");
  view.setUint32(4, 36 + dataBytes, true);
  writeAscii(view, 8, "WAVE");
  writeAscii(view, 12, "fmt ");
  view.setUint32(16, 16, true); // PCM chunk size
  view.setUint16(20, 1, true); // PCM format
  view.setUint16(22, 1, true); // mono
  view.setUint32(24, targetSampleRate, true);
  view.setUint32(28, targetSampleRate * 2, true); // byte rate = sr * ch * 2
  view.setUint16(32, 2, true); // block align
  view.setUint16(34, 16, true); // bits per sample
  writeAscii(view, 36, "data");
  view.setUint32(40, dataBytes, true);

  let offset = 44;
  for (let i = 0; i < resampled.length; i++) {
    const clamped = Math.max(-1, Math.min(1, resampled[i]));
    const int16 = clamped < 0 ? Math.round(clamped * 32768) : Math.round(clamped * 32767);
    view.setInt16(offset, int16, true);
    offset += 2;
  }

  return new Blob([buffer], { type: "audio/wav" });
}

function writeAscii(view: DataView, offset: number, text: string): void {
  for (let i = 0; i < text.length; i++) {
    view.setUint8(offset + i, text.charCodeAt(i));
  }
}
