/**
 * Tests for the Pre-Dub ("Dub First") flow helpers in content.js:
 * - encodeWavBlob produces a valid 16-bit PCM mono WAV
 * - wsToHttpUrl converts WebSocket URLs to HTTP API URLs
 * - decodeWavBytesToBuffer falls back to manual PCM decode
 */

const { SinhalaDubber } = require('./content.js');

function createDubber(overrides = {}) {
  const d = Object.create(SinhalaDubber.prototype);
  SinhalaDubber.prototype._initState.call(d);
  Object.assign(d, overrides);
  return d;
}

// jsdom's Blob has no arrayBuffer(); read via FileReader instead
function blobToBytes(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(new Uint8Array(reader.result));
    reader.onerror = () => reject(reader.error);
    reader.readAsArrayBuffer(blob);
  });
}

describe('Pre-Dub helpers', () => {
  let dubber;

  beforeEach(() => {
    jest.clearAllMocks();
    dubber = createDubber({});
  });

  test('encodeWavBlob produces a valid mono 16-bit PCM WAV', async () => {
    const sampleRate = 16000;
    const audio = new Float32Array(sampleRate);
    for (let i = 0; i < audio.length; i++) {
      audio[i] = 0.5 * Math.sin(2 * Math.PI * 440 * (i / sampleRate));
    }

    const blob = dubber.encodeWavBlob(audio, sampleRate);

    expect(blob).toBeInstanceOf(Blob);
    expect(blob.type).toBe('audio/wav');
    expect(blob.size).toBe(44 + sampleRate * 2);

    // Parse header from blob bytes
    const bytes = new Uint8Array(await blobToBytes(blob));
    const readStr = (off, len) => String.fromCharCode(...bytes.slice(off, off + len));
    const view = new DataView(bytes.buffer);

    expect(readStr(0, 4)).toBe('RIFF');
    expect(readStr(8, 4)).toBe('WAVE');
    expect(readStr(12, 4)).toBe('fmt ');
    expect(view.getUint16(20, true)).toBe(1);  // PCM
    expect(view.getUint16(22, true)).toBe(1);  // mono
    expect(view.getUint32(24, true)).toBe(sampleRate);
    expect(view.getUint16(34, true)).toBe(16); // bits per sample
    expect(readStr(36, 4)).toBe('data');
    expect(view.getUint32(40, true)).toBe(sampleRate * 2);

    // First PCM sample is ~0.5 * 32767 (sine starts at 0 -> first sample 0)
    expect(view.getInt16(44, true)).toBe(0);
  });

  test('encodeWavBlob clamps samples to [-1, 1]', async () => {
    const audio = new Float32Array([2.0, -2.0, 0.5, -0.5]);
    const blob = dubber.encodeWavBlob(audio, 16000);
    const bytes = new Uint8Array(await blobToBytes(blob));
    const view = new DataView(bytes.buffer);

    expect(view.getInt16(44, true)).toBe(32767);   // clamped
    expect(view.getInt16(46, true)).toBe(-32767);  // clamped
    expect(view.getInt16(48, true)).toBe(16383);   // 0.5 * 32767 truncated
    expect(view.getInt16(50, true)).toBe(-16383);  // -0.5 * 32767 truncated
  });

  test('wsToHttpUrl converts wss/ws URLs to http API URLs', () => {
    expect(dubber.wsToHttpUrl('wss://example.com/ws')).toBe('https://example.com');
    expect(dubber.wsToHttpUrl('wss://example.com/ws/')).toBe('https://example.com');
    expect(dubber.wsToHttpUrl('ws://localhost:7860/ws')).toBe('http://localhost:7860');
    expect(dubber.wsToHttpUrl('wss://huggingface.co/spaces/user/app/ws')).toBe(
      'https://huggingface.co/spaces/user/app'
    );
  });

  test('decodeWavBytesToBuffer falls back to manual PCM decode when Web Audio fails', async () => {
    const sampleRate = 16000;
    const audio = new Float32Array(sampleRate);
    for (let i = 0; i < audio.length; i++) {
      audio[i] = Math.sin(2 * Math.PI * 440 * (i / sampleRate)) * 0.5;
    }

    const blob = dubber.encodeWavBlob(audio, sampleRate);
    const bytes = new Uint8Array(await blobToBytes(blob));

    const fakeContext = {
      decodeAudioData: jest.fn(() => Promise.reject(new Error('decode failed'))),
      createBuffer: jest.fn((channels, length, sr) => ({
        channels, length, sr,
        copyToChannel: jest.fn(),
        getChannelData: jest.fn(() => new Float32Array(length))
      }))
    };
    dubber.audioContext = fakeContext;

    const buffer = await dubber.decodeWavBytesToBuffer(bytes);

    expect(fakeContext.createBuffer).toHaveBeenCalledWith(1, sampleRate, 16000);
    expect(buffer.length).toBe(sampleRate);
  });
});