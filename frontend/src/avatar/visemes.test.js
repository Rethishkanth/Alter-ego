import { describe, expect, it } from 'vitest';
import { bandEnergiesToVisemes, createLipSyncState, nextBlinkDelayMs, proceduralViseme } from './visemes.js';

const SR = 48000;
const FFT = 1024;

function frame(fill) {
    const freq = new Uint8Array(FFT / 2);
    const binHz = SR / FFT;
    fill(freq, binHz);
    return freq;
}

describe('visemes', () => {
    it('silence gives near-zero weights', () => {
        const state = createLipSyncState();
        let w;
        for (let i = 0; i < 30; i += 1) w = bandEnergiesToVisemes(new Uint8Array(FFT / 2), SR, FFT, state);
        for (const v of Object.values(w)) expect(v).toBeLessThan(0.05);
    });

    it('mid band drives aa', () => {
        const state = createLipSyncState();
        const mid = frame((f, hz) => {
            for (let i = 0; i < f.length; i += 1) if (i * hz >= 800 && i * hz <= 2000) f[i] = 200;
        });
        let w;
        for (let i = 0; i < 10; i += 1) w = bandEnergiesToVisemes(mid, SR, FFT, state);
        expect(w.aa).toBeGreaterThan(0.5);
        expect(w.aa).toBeGreaterThan(w.ee);
    });

    it('attack faster than release', () => {
        const state = createLipSyncState();
        const mid = frame((f, hz) => {
            for (let i = 0; i < f.length; i += 1) if (i * hz >= 800 && i * hz <= 2000) f[i] = 200;
        });
        const up = bandEnergiesToVisemes(mid, SR, FFT, state).aa;
        for (let i = 0; i < 20; i += 1) bandEnergiesToVisemes(mid, SR, FFT, state);
        const peak = state.weights.aa;
        const down = bandEnergiesToVisemes(new Uint8Array(FFT / 2), SR, FFT, state).aa;
        expect(up / 1).toBeGreaterThan(0.4); // rose by roughly attack share in one frame
        expect(peak - down).toBeLessThan(up);
        expect(peak - down).toBeGreaterThan(0);
    });

    it('procedural viseme oscillates while speaking and is zero when silent', () => {
        const values = [0, 0.02, 0.04, 0.06, 0.08, 0.1].map((t) => proceduralViseme(t, true).aa);
        expect(Math.max(...values)).toBeGreaterThan(0.5);
        expect(Math.min(...values)).toBeLessThan(0.5);
        for (const v of values) {
            expect(v).toBeGreaterThanOrEqual(0.1 - 1e-9);
            expect(v).toBeLessThanOrEqual(0.7 + 1e-9);
        }
        expect(Object.values(proceduralViseme(0.03, false)).every((v) => v === 0)).toBe(true);
    });

    it('blink delay within bounds', () => {
        expect(nextBlinkDelayMs(() => 0)).toBe(2500);
        expect(nextBlinkDelayMs(() => 1)).toBe(6000);
        const d = nextBlinkDelayMs();
        expect(d).toBeGreaterThanOrEqual(2500);
        expect(d).toBeLessThanOrEqual(6000);
    });
});
