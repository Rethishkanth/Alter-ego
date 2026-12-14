import { describe, expect, it } from 'vitest';
import {
    BLINK_CLOSE_MS,
    BLINK_HOLD_MS,
    BLINK_MAX_GAP_MS,
    BLINK_MIN_GAP_MS,
    BLINK_TOTAL_MS,
    GAZE_MAX_X,
    GAZE_MAX_Y,
    blinkAmount,
    browPose,
    createBlinkState,
    createGazeState,
    nextBlinkGapMs,
    speakingNod,
    stepBlink,
    stepGaze,
} from './motion.js';

/** Deterministic random numbers for the tests. */
function seeded(seed = 1) {
    let s = seed;
    return () => {
        s = (s * 16807) % 2147483647;
        return (s - 1) / 2147483646;
    };
}

describe('blinkAmount', () => {
    it('opens, shuts, holds and opens again', () => {
        expect(blinkAmount(0)).toBe(0);
        expect(blinkAmount(BLINK_CLOSE_MS / 2)).toBeGreaterThan(0.3);
        expect(blinkAmount(BLINK_CLOSE_MS + BLINK_HOLD_MS / 2)).toBe(1);
        expect(blinkAmount(BLINK_TOTAL_MS - 1)).toBeLessThan(0.05);
        expect(blinkAmount(BLINK_TOTAL_MS)).toBe(0);
        expect(blinkAmount(-5)).toBe(0);
    });

    it('closes faster than it opens', () => {
        const closing = BLINK_CLOSE_MS;
        const opening = BLINK_TOTAL_MS - BLINK_CLOSE_MS - BLINK_HOLD_MS;
        expect(closing).toBeLessThan(opening);
        expect(BLINK_TOTAL_MS).toBeLessThan(300); // a blink is quick
    });

    it('stays within 0..1', () => {
        for (let ms = -10; ms < BLINK_TOTAL_MS + 10; ms += 1) {
            const v = blinkAmount(ms);
            expect(v).toBeGreaterThanOrEqual(0);
            expect(v).toBeLessThanOrEqual(1);
        }
    });
});

describe('blink schedule', () => {
    it('waits between 2.2 and 5.6 seconds between blinks', () => {
        expect(nextBlinkGapMs(() => 0)).toBe(BLINK_MIN_GAP_MS);
        expect(nextBlinkGapMs(() => 1)).toBe(BLINK_MAX_GAP_MS);
    });

    it('blinks a plausible number of times per minute and always reopens', () => {
        const rand = seeded(7);
        const state = createBlinkState();
        let blinks = 0;
        let wasShut = false;
        for (let ms = 0; ms < 60000; ms += 16) {
            const v = stepBlink(state, ms, rand);
            const shut = v > 0.9;
            if (shut && !wasShut) blinks += 1;
            wasShut = shut;
        }
        expect(blinks).toBeGreaterThanOrEqual(10);
        expect(blinks).toBeLessThanOrEqual(30);
    });

    it('does not blink in the first moment', () => {
        const state = createBlinkState();
        expect(stepBlink(state, 0, () => 0.5)).toBe(0);
        expect(stepBlink(state, 1000, () => 0.5)).toBe(0);
    });
});

describe('gaze', () => {
    it('darts around but stays within small angles', () => {
        const rand = seeded(3);
        const g = createGazeState();
        const xs = new Set();
        for (let t = 0; t < 30; t += 1 / 60) {
            stepGaze(g, t, 1 / 60, rand);
            expect(Math.abs(g.x)).toBeLessThanOrEqual(GAZE_MAX_X + 1e-9);
            expect(Math.abs(g.y)).toBeLessThanOrEqual(GAZE_MAX_Y + 1e-9);
            xs.add(g.x.toFixed(3));
        }
        expect(xs.size).toBeGreaterThan(10);
    });
});

describe('brows and nod', () => {
    it('are still with reduced motion', () => {
        expect(browPose(3, 1, true)).toEqual({ raise: 0, tilt: 0 });
        expect(speakingNod(3, 1, true)).toBe(0);
    });

    it('move more while speaking than when quiet', () => {
        let quiet = 0;
        let talking = 0;
        for (let t = 0; t < 10; t += 0.05) {
            quiet = Math.max(quiet, browPose(t, 0).raise);
            talking = Math.max(talking, browPose(t, 1).raise);
        }
        expect(talking).toBeGreaterThan(quiet * 3);
        expect(talking).toBeLessThan(0.1);
    });
});
