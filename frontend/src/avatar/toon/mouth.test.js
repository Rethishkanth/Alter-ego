import { describe, expect, it } from 'vitest';
import {
    MOUTH_PARAMS,
    MOUTH_SHAPES,
    SPEECH_PATTERN,
    SYLLABLES_PER_SECOND,
    amplitudeToMouthWeights,
    blendMouthParams,
    easeMouthWeights,
    followAmplitude,
    mouthCurves,
    normalizeMouthWeights,
    openingHeight,
    shapeWeights,
    visemeAmplitude,
} from './mouth.js';

const sum = (w) => Object.values(w).reduce((a, b) => a + b, 0);

describe('mouth shapes', () => {
    it('has the six named shapes, each with the same parameters', () => {
        expect(MOUTH_SHAPES).toEqual(['closed', 'small', 'ah', 'ee', 'oo', 'fv']);
        const keys = Object.keys(MOUTH_PARAMS.closed).sort();
        for (const name of MOUTH_SHAPES) expect(Object.keys(MOUTH_PARAMS[name]).sort()).toEqual(keys);
    });

    it('shapes are visibly different from each other', () => {
        const closed = MOUTH_PARAMS.closed;
        expect(openingHeight(closed)).toBe(0);
        expect(openingHeight(MOUTH_PARAMS.ah)).toBeGreaterThan(openingHeight(MOUTH_PARAMS.small) * 2);
        expect(MOUTH_PARAMS.ee.width).toBeGreaterThan(MOUTH_PARAMS.ah.width);
        expect(MOUTH_PARAMS.oo.width).toBeLessThan(MOUTH_PARAMS.small.width);
        expect(MOUTH_PARAMS.oo.pucker).toBeGreaterThan(0);
        expect(MOUTH_PARAMS.fv.lipTuck).toBe(1);
        expect(MOUTH_PARAMS.fv.teeth).toBeGreaterThan(openingHeight(MOUTH_PARAMS.fv)); // teeth fill the gap
    });
});

describe('normalizeMouthWeights', () => {
    it('fills the remainder with closed', () => {
        const w = normalizeMouthWeights({ ah: 0.3 });
        expect(w.ah).toBeCloseTo(0.3);
        expect(w.closed).toBeCloseTo(0.7);
        expect(sum(w)).toBeCloseTo(1);
    });

    it('no input is a closed mouth', () => {
        expect(normalizeMouthWeights()).toMatchObject({ closed: 1, ah: 0, ee: 0 });
    });

    it('scales down open shapes that add up past 1', () => {
        const w = normalizeMouthWeights({ ah: 1, ee: 1 });
        expect(w.ah).toBeCloseTo(0.5);
        expect(w.ee).toBeCloseTo(0.5);
        expect(w.closed).toBe(0);
    });

    it('ignores junk values and unknown names', () => {
        const w = normalizeMouthWeights({ ah: -2, ee: Number.NaN, nope: 1, oo: '1' });
        expect(w.closed).toBe(1);
        expect(w).not.toHaveProperty('nope');
    });
});

describe('shapeWeights and blendMouthParams', () => {
    it('a full single shape blends to exactly that shape', () => {
        for (const name of MOUTH_SHAPES) {
            const p = blendMouthParams(shapeWeights(name, 1));
            for (const [key, value] of Object.entries(MOUTH_PARAMS[name])) expect(p[key]).toBeCloseTo(value, 10);
        }
    });

    it('half a shape is halfway between closed and the shape', () => {
        const p = blendMouthParams(shapeWeights('ah', 0.5));
        const mid = (MOUTH_PARAMS.closed.openBottom + MOUTH_PARAMS.ah.openBottom) / 2;
        expect(p.openBottom).toBeCloseTo(mid, 10);
    });

    it('unknown shape names give a closed mouth', () => {
        expect(shapeWeights('xx', 1).closed).toBe(1);
    });

    it('opening grows steadily with the weight', () => {
        let last = -1;
        for (let k = 0; k <= 10; k += 1) {
            const h = openingHeight(blendMouthParams(shapeWeights('ah', k / 10)));
            expect(h).toBeGreaterThan(last);
            last = h;
        }
    });
});

describe('easeMouthWeights', () => {
    it('moves toward the target without overshooting and gets there', () => {
        const current = normalizeMouthWeights({});
        const target = shapeWeights('ee', 1);
        easeMouthWeights(current, target, 1 / 60);
        expect(current.ee).toBeGreaterThan(0);
        expect(current.ee).toBeLessThan(1);
        for (let i = 0; i < 120; i += 1) easeMouthWeights(current, target, 1 / 60);
        expect(current.ee).toBeCloseTo(1, 3);
        expect(current.closed).toBeCloseTo(0, 3);
    });

    it('is frame-rate independent', () => {
        const a = normalizeMouthWeights({});
        const b = normalizeMouthWeights({});
        const target = shapeWeights('ah', 1);
        for (let i = 0; i < 6; i += 1) easeMouthWeights(a, target, 1 / 60);
        for (let i = 0; i < 3; i += 1) easeMouthWeights(b, target, 1 / 30);
        expect(a.ah).toBeCloseTo(b.ah, 6);
    });
});

describe('amplitudeToMouthWeights', () => {
    it('is closed when silent', () => {
        for (const t of [0, 0.3, 7.1]) expect(amplitudeToMouthWeights(0, t).closed).toBe(1);
    });

    it('cycles through several open shapes while speaking', () => {
        const seen = new Set();
        for (let t = 0; t < 3; t += 1 / 60) {
            const w = amplitudeToMouthWeights(0.46, t);
            expect(sum(w)).toBeCloseTo(1);
            const top = MOUTH_SHAPES.filter((n) => n !== 'closed').sort((x, y) => w[y] - w[x])[0];
            seen.add(top);
        }
        for (const shape of ['ah', 'ee', 'oo', 'fv', 'small']) expect(seen.has(shape)).toBe(true);
    });

    it('is deterministic for the same time and loudness', () => {
        expect(amplitudeToMouthWeights(0.4, 1.234)).toEqual(amplitudeToMouthWeights(0.4, 1.234));
    });

    it('opens wider for louder speech', () => {
        const t = 0.5 / SYLLABLES_PER_SECOND; // middle of the first syllable
        const quiet = amplitudeToMouthWeights(0.15, t);
        const loud = amplitudeToMouthWeights(0.5, t);
        expect(quiet.closed).toBeGreaterThan(loud.closed);
        expect(loud[SPEECH_PATTERN[0]]).toBeGreaterThan(0.6);
    });

    it('keeps the mouth visibly open through the speech signal', () => {
        for (let t = 0; t < 2; t += 0.01) {
            expect(openingHeight(blendMouthParams(amplitudeToMouthWeights(0.46, t)))).toBeGreaterThan(0.02);
        }
    });
});

describe('visemeAmplitude', () => {
    it('takes the loudest VRM viseme weight', () => {
        expect(visemeAmplitude({ aa: 0.46, ih: 0.1, ou: 0, ee: 0.2, oh: 0 })).toBeCloseTo(0.46);
        expect(visemeAmplitude(null)).toBe(0);
        expect(visemeAmplitude({ aa: 3 })).toBe(1);
    });
});

describe('mouthCurves', () => {
    it('keeps a thin dark line when closed and a tall opening for ah', () => {
        const mid = 12;
        const closed = mouthCurves(MOUTH_PARAMS.closed, 25);
        const ah = mouthCurves(MOUTH_PARAMS.ah, 25);
        const closedGap = closed.upper[mid] - closed.lower[mid];
        const ahGap = ah.upper[mid] - ah.lower[mid];
        expect(closedGap).toBeGreaterThan(0);
        expect(closedGap).toBeLessThan(0.03);
        expect(ahGap).toBeGreaterThan(0.3);
    });

    it('keeps teeth and tongue inside the opening, except f/v teeth resting on the lip', () => {
        for (const name of MOUTH_SHAPES) {
            const c = mouthCurves(MOUTH_PARAMS[name], 25);
            for (let i = 0; i < 25; i += 1) {
                expect(c.teethBottom[i]).toBeLessThanOrEqual(c.upper[i] + 1e-9);
                expect(c.tongueTop[i]).toBeLessThanOrEqual(c.upper[i] + 1e-9);
                expect(c.upperOuter[i]).toBeGreaterThanOrEqual(c.upper[i]);
                expect(c.lowerOuter[i]).toBeLessThanOrEqual(c.lower[i]);
                if (name !== 'fv') expect(c.teethBottom[i]).toBeGreaterThanOrEqual(c.lower[i] - 1e-9);
            }
        }
        const fv = mouthCurves(MOUTH_PARAMS.fv, 25);
        expect(fv.teethBottom[12]).toBeLessThan(fv.lower[12]);
    });

    it('is left-right symmetric', () => {
        const c = mouthCurves(MOUTH_PARAMS.ee, 25);
        for (let i = 0; i < 25; i += 1) {
            expect(c.x[i]).toBeCloseTo(-c.x[24 - i], 10);
            expect(c.upper[i]).toBeCloseTo(c.upper[24 - i], 10);
            expect(c.lower[i]).toBeCloseTo(c.lower[24 - i], 10);
        }
    });
});

describe('followAmplitude', () => {
    it('rides over quick dips in the signal and returns to 0 in silence', () => {
        let env = 0;
        let min = 1;
        for (let t = 0; t < 2; t += 1 / 60) {
            env = followAmplitude(env, 0.4 + 0.3 * Math.sin(2 * Math.PI * 8 * t), 1 / 60);
            if (t > 0.5) min = Math.min(min, env);
        }
        expect(min).toBeGreaterThan(0.3); // the raw signal dips to 0.1
        for (let i = 0; i < 90; i += 1) env = followAmplitude(env, 0, 1 / 60);
        expect(env).toBe(0);
    });
});
