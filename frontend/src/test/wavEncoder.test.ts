import { describe, expect, it } from "vitest";
import { encodeMonoWav16k } from "../media/wavEncoder";

describe("encodeMonoWav16k", () => {
  it("produces a valid 16 kHz mono 16-bit PCM WAV within the 200 KB limit", async () => {
    // 4 seconds at 48 kHz -> should be clamped to 3 s at 16 kHz (48000 samples * 2 + 44 = 96044 bytes)
    const input = new Float32Array(48000 * 4);
    for (let i = 0; i < input.length; i++) {
      input[i] = Math.sin((2 * Math.PI * 440 * i) / 48000) * 0.5;
    }

    const blob = encodeMonoWav16k(input, 48000);
    expect(blob.type).toBe("audio/wav");
    expect(blob.size).toBe(96044);
    expect(blob.size).toBeLessThanOrEqual(204800);

    const buf = await new Promise<ArrayBuffer>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result as ArrayBuffer);
      reader.onerror = () => reject(reader.error);
      reader.readAsArrayBuffer(blob);
    });
    const view = new DataView(buf);
    const riff = String.fromCharCode(view.getUint8(0), view.getUint8(1), view.getUint8(2), view.getUint8(3));
    const wave = String.fromCharCode(view.getUint8(8), view.getUint8(9), view.getUint8(10), view.getUint8(11));

    expect(riff).toBe("RIFF");
    expect(wave).toBe("WAVE");
    expect(view.getUint16(20, true)).toBe(1); // PCM
    expect(view.getUint16(22, true)).toBe(1); // mono
    expect(view.getUint32(24, true)).toBe(16000); // 16 kHz
    expect(view.getUint16(34, true)).toBe(16); // 16-bit
  });
});
