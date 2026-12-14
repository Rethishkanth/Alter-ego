import { describe, expect, it } from 'vitest';
import {
    CLOSE_WITHIN_S,
    SLOT_SECONDS,
    SPEECH_VISEMES,
    VISEME_CYCLE,
    createLipSyncState,
    easeToward,
    loudness,
    pickViseme,
    shapeWeights,
    stepLipSync,
} from './lipsync.js';

const DT = 1 / 60;

function run(state, seconds, amplitude, startT = 0) {
    let t = startT;
    for (let i = 0; i < Math.round(seconds / DT); i += 1) {
        t += DT;
        stepLipSync(state, amplitude, t, DT);
    }
    return t;
}

describe('pickViseme', () => {
    it('only returns speech visemes and is deterministic', () => {
        for (let t = 0; t < 20; t += 0.05) {
            expect(SPEECH_VISEMES).toContain(pickViseme(t));
            expect(pickViseme(t)).toBe(pickViseme(t));
        }
    });

    it('holds a shape for a slot and uses every viseme over time', () => {
        expect(pickViseme(0.001)).toBe(pickViseme(SLOT_SECONDS * 0.9));
        const seen = new Set();
        for (let t = 0; t < 30; t += SLOT_SECONDS) seen.add(pickViseme(t));
        expect(seen.size).toBe(SPEECH_VISEMES.length);
    });

    it('favours the open vowel', () => {
        const counts = {};
        for (const v of VISEME_CYCLE) counts[v] = (counts[v] || 0) + 1;
        expect(counts.viseme_aa).toBeGreaterThan(counts.viseme_FF);
    });
});

describe('stepLipSync', () => {
    it('stays closed in silence', () => {
        const s = createLipSyncState();
        run(s, 1, 0);
        for (const v of Object.values(s.weights)) expect(v).toBe(0);
    });

    it('opens while loud and scales with amplitude', () => {
        const loud = createLipSyncState();
        const soft = createLipSyncState();
        run(loud, 0.6, 1);
        run(soft, 0.6, 0.25);
        const sum = (s) => Object.values(s.weights).reduce((a, b) => a + b, 0);
        expect(sum(loud)).toBeGreaterThan(0.2);
        expect(sum(loud)).toBeGreaterThan(sum(soft));
    });

    it('keeps weights in range and never exceeds the rig-safe maximum', () => {
        const s = createLipSyncState();
        let t = 0;
        for (let i = 0; i < 600; i += 1) {
            t += DT;
            stepLipSync(s, 1, t, DT);
            for (const v of Object.values(s.weights)) {
                expect(v).toBeGreaterThanOrEqual(0);
                expect(v).toBeLessThanOrEqual(0.9);
            }
        }
    });

    it('blends without popping: no weight jumps more than 0.5 in one frame', () => {
        const s = createLipSyncState();
        let t = 0;
        let prev = { ...s.weights };
        let maxJump = 0;
        for (let i = 0; i < 900; i += 1) {
            t += DT;
            stepLipSync(s, i % 200 < 150 ? 0.9 : 0, t, DT);
            for (const name of SPEECH_VISEMES) maxJump = Math.max(maxJump, Math.abs(s.weights[name] - prev[name]));
            prev = { ...s.weights };
        }
        expect(maxJump).toBeLessThan(0.5);
    });

    it('closes completely within the close time after speech stops', () => {
        const s = createLipSyncState();
        const t = run(s, 1, 1);
        expect(Object.values(s.weights).some((v) => v > 0.2)).toBe(true);
        run(s, CLOSE_WITHIN_S, 0, t);
        for (const v of Object.values(s.weights)) expect(v).toBe(0);
    });

    it('survives odd input', () => {
        const s = createLipSyncState();
        stepLipSync(s, NaN, 1, DT);
        stepLipSync(s, undefined, 1, DT);
        stepLipSync(s, 5, 1, 0);
        for (const v of Object.values(s.weights)) expect(Number.isFinite(v)).toBe(true);
    });
});

describe('shapeWeights and easeToward', () => {
    it('maps shorthand and toon names to visemes', () => {
        expect(shapeWeights('ah')).toEqual({ viseme_aa: 1 });
        expect(shapeWeights('oo', 0.5)).toEqual({ viseme_U: 0.5 });
        expect(shapeWeights('viseme_FF')).toEqual({ viseme_FF: 1 });
        expect(shapeWeights('closed')).toEqual({});
        expect(shapeWeights('nonsense')).toEqual({});
        expect(shapeWeights(null)).toEqual({});
    });

    it('eases toward a target and back to exactly zero', () => {
        const cur = {};
        for (let i = 0; i < 30; i += 1) easeToward(cur, { viseme_O: 1 }, DT);
        expect(cur.viseme_O).toBeGreaterThan(0.7);
        for (let i = 0; i < 30; i += 1) easeToward(cur, {}, DT);
        expect(cur.viseme_O).toBe(0);
    });
});

describe('loudness', () => {
    it('takes the largest driver weight', () => {
        expect(loudness({ aa: 0.2, ih: 0.7, ou: 0, ee: 0, oh: 0 })).toBe(0.7);
        expect(loudness(null)).toBe(0);
    });
});
