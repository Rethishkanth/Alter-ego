// Mouth shapes for the procedural avatar. Pure functions, no three.js, so they can be tested.
//
// A mouth is described by a small set of numbers (MouthParams). Each named shape is one set of
// numbers; a blend of shapes is the weighted average of their numbers. The geometry is rebuilt
// from the blended numbers every frame (see mouthCurves), so any blend is a valid mouth.
//
// Units are head radii: the head is a deformed unit sphere.

export const MOUTH_SHAPES = ['closed', 'small', 'ah', 'ee', 'oo', 'fv'];

/**
 * @typedef {object} MouthParams
 * @property {number} width       half-width of the lip line
 * @property {number} openTop     how far the upper lip lifts at the centre
 * @property {number} openBottom  how far the lower lip drops at the centre
 * @property {number} square      superellipse exponent of the opening (2 round, 4 boxy)
 * @property {number} smile       lift of the corners relative to the centre
 * @property {number} upperLip    upper lip thickness at the centre
 * @property {number} lowerLip    lower lip thickness at the centre
 * @property {number} pucker      lips pushed forward (and thickened) for rounded vowels
 * @property {number} teeth       height of the visible upper teeth strip
 * @property {number} tongue      height of the visible tongue
 * @property {number} lipTuck     lower lip pulled up and back under the teeth (f, v)
 */

/** @type {Record<string, MouthParams>} */
export const MOUTH_PARAMS = {
    closed: { width: 0.23, openTop: 0, openBottom: 0, square: 2.6, smile: 0.04, upperLip: 0.035, lowerLip: 0.05, pucker: 0, teeth: 0, tongue: 0, lipTuck: 0 },
    small: { width: 0.21, openTop: 0.035, openBottom: 0.075, square: 2.4, smile: 0.03, upperLip: 0.035, lowerLip: 0.048, pucker: 0, teeth: 0.035, tongue: 0.03, lipTuck: 0 },
    ah: { width: 0.25, openTop: 0.085, openBottom: 0.25, square: 2.3, smile: 0.01, upperLip: 0.032, lowerLip: 0.042, pucker: 0, teeth: 0.055, tongue: 0.085, lipTuck: 0 },
    ee: { width: 0.32, openTop: 0.06, openBottom: 0.08, square: 4.2, smile: 0.06, upperLip: 0.028, lowerLip: 0.035, pucker: 0, teeth: 0.065, tongue: 0.014, lipTuck: 0 },
    oo: { width: 0.15, openTop: 0.095, openBottom: 0.125, square: 2, smile: -0.01, upperLip: 0.065, lowerLip: 0.07, pucker: 0.07, teeth: 0.018, tongue: 0.024, lipTuck: 0 },
    fv: { width: 0.23, openTop: 0.08, openBottom: -0.005, square: 3.4, smile: 0.02, upperLip: 0.033, lowerLip: 0.075, pucker: 0, teeth: 0.13, tongue: 0, lipTuck: 1 },
};

const PARAM_KEYS = Object.keys(MOUTH_PARAMS.closed);

/** Clamp to 0..1; NaN and non-numbers become 0. */
function unit(v) {
    return typeof v === 'number' && v > 0 ? Math.min(1, v) : 0;
}

/**
 * Normalise a partial map of shape weights so all six weights sum to 1.
 * Shapes other than `closed` are clamped to 0..1; if they sum above 1 they are scaled down,
 * otherwise `closed` takes up the remainder (no input means a closed mouth).
 * @param {Partial<Record<string, number>>} weights
 * @returns {Record<string, number>}
 */
export function normalizeMouthWeights(weights = {}) {
    const out = {};
    let open = 0;
    for (const name of MOUTH_SHAPES) {
        if (name === 'closed') continue;
        out[name] = unit(weights[name]);
        open += out[name];
    }
    if (open > 1) {
        for (const name of MOUTH_SHAPES) if (name !== 'closed') out[name] /= open;
        out.closed = 0;
    } else {
        out.closed = 1 - open;
    }
    return out;
}

/** Weights for a single shape at `weight` (0..1); the rest is closed. Unknown names give a closed mouth. */
export function shapeWeights(name, weight = 1) {
    if (!MOUTH_SHAPES.includes(name) || name === 'closed') return normalizeMouthWeights({});
    return normalizeMouthWeights({ [name]: weight });
}

/**
 * Weighted average of the shape parameters.
 * @param {Partial<Record<string, number>>} weights  any map; it is normalised first
 * @returns {MouthParams}
 */
export function blendMouthParams(weights) {
    const w = normalizeMouthWeights(weights);
    const out = {};
    for (const key of PARAM_KEYS) out[key] = 0;
    for (const name of MOUTH_SHAPES) {
        const k = w[name];
        if (!k) continue;
        const p = MOUTH_PARAMS[name];
        for (const key of PARAM_KEYS) out[key] += p[key] * k;
    }
    return out;
}

/**
 * Move `current` weights toward `target` with a frame-rate independent exponential ease.
 * Mutates and returns `current`.
 * @param {Record<string, number>} current
 * @param {Record<string, number>} target
 * @param {number} dt seconds since the last frame
 * @param {number} rate higher is snappier (about 1/rate seconds to get most of the way)
 */
export function easeMouthWeights(current, target, dt, rate = 20) {
    const k = 1 - Math.exp(-Math.max(0, dt) * rate);
    for (const name of MOUTH_SHAPES) {
        const from = current[name] ?? (name === 'closed' ? 1 : 0);
        current[name] = from + ((target[name] ?? 0) - from) * k;
    }
    return current;
}

// The order of open shapes while speech plays. Deterministic, so the same moment of a reply always looks the same.
export const SPEECH_PATTERN = ['ah', 'ee', 'small', 'oo', 'ah', 'fv', 'ee', 'ah', 'small', 'oo', 'ee', 'ah'];
export const SYLLABLES_PER_SECOND = 5.5;
const AMPLITUDE_FULL = 0.5; // the lip-sync signal sits around 0.46 while speech plays
const AMPLITUDE_GATE = 0.04;

/**
 * Turn a single loudness value into mouth weights by stepping through SPEECH_PATTERN.
 * Each syllable opens and partly closes again, so the mouth visibly moves; louder speech opens wider.
 * @param {number} amplitude 0..1 (silence is 0)
 * @param {number} t seconds
 * @returns {Record<string, number>} normalised weights
 */
export function amplitudeToMouthWeights(amplitude, t) {
    const level = Math.min(1, Math.max(0, (amplitude - AMPLITUDE_GATE) / (AMPLITUDE_FULL - AMPLITUDE_GATE)));
    if (level <= 0) return normalizeMouthWeights({});
    const pos = Math.max(0, t) * SYLLABLES_PER_SECOND;
    const index = Math.floor(pos);
    const phase = pos - index;
    const shape = SPEECH_PATTERN[index % SPEECH_PATTERN.length];
    // Open quickly, close more slowly, never fully shut mid-speech.
    const envelope = 0.35 + 0.65 * Math.sin(Math.PI * Math.min(1, phase * 1.15)) ** 0.8;
    const amount = Math.min(1, level * envelope);
    const weights = { [shape]: amount * 0.85 };
    if (shape !== 'small') weights.small = amount * 0.15;
    return normalizeMouthWeights(weights);
}

/**
 * Envelope follower for the loudness signal: rises fast, falls slowly, so a wobbling signal
 * keeps the mouth moving through the syllable pattern instead of snapping shut on every dip.
 * Falls to exactly 0 shortly after the input goes silent.
 */
export function followAmplitude(prev, input, dt, attack = 30, release = 6) {
    const target = Math.max(0, Math.min(1, input || 0));
    const rate = target > prev ? attack : release;
    const next = prev + (target - prev) * (1 - Math.exp(-Math.max(0, dt) * rate));
    return next < 0.01 && target === 0 ? 0 : next;
}

/** Loudness from the VRM-style viseme weights the lip-sync driver produces ({aa, ih, ou, ee, oh}). */
export function visemeAmplitude(weights) {
    if (!weights) return 0;
    let max = 0;
    for (const key of ['aa', 'ih', 'ou', 'ee', 'oh']) {
        const v = weights[key];
        if (typeof v === 'number' && v > max) max = v;
    }
    return Math.min(1, max);
}

/** Superellipse profile: 1 at the centre, 0 at |u| >= 1. */
function profile(u, n) {
    const a = Math.min(1, Math.abs(u));
    return (1 - a ** n) ** (1 / n);
}

/**
 * Sample the mouth curves across the lip line. All y values are relative to the mouth centre.
 * Returned arrays have `samples` entries for x from -extent to +extent, where the lips reach a
 * little past the corners of the opening.
 * @param {MouthParams} p
 * @param {number} samples
 */
export function mouthCurves(p, samples = 25) {
    const extent = p.width * 1.12;
    const minGap = 0.02; // a closed mouth keeps a thin dark line
    const x = [];
    const upper = [];  // upper edge of the opening (bottom of the upper lip)
    const lower = [];  // lower edge of the opening (top of the lower lip)
    const upperOuter = []; // top of the upper lip
    const lowerOuter = []; // bottom of the lower lip
    const teethBottom = [];
    const tongueTop = [];
    for (let i = 0; i < samples; i += 1) {
        const xi = -extent + (2 * extent * i) / (samples - 1);
        const u = xi / p.width;
        const s = profile(u, p.square);
        const centre = p.smile * Math.min(1, u * u);
        const gap = minGap * Math.sqrt(s);
        const up = centre + Math.max(p.openTop * s, gap * 0.5);
        // f/v: the lower lip rides up toward the teeth
        const down = centre - Math.max(p.openBottom * s, gap * 0.5);
        const lipTaper = 0.25 + 0.75 * profile(xi / extent, 2);
        const fullTaper = profile(xi / extent, 1.6);
        const upLip = p.upperLip * lipTaper * fullTaper;
        const loLip = p.lowerLip * lipTaper * fullTaper;
        // Cupid's bow: a small dip in the middle of the upper lip.
        const bow = 1 - 0.25 * Math.exp(-((u / 0.18) ** 2));
        x.push(xi);
        upper.push(up);
        lower.push(down);
        upperOuter.push(up + upLip * bow);
        lowerOuter.push(down - loLip);
        const teethWidth = profile(u / 0.86, 2.5);
        // f/v: the teeth rest on (overlap) the tucked lower lip
        teethBottom.push(Math.max(down - p.lipTuck * 0.025 * teethWidth, up - p.teeth * teethWidth));
        const tongueWidth = profile(u / 0.72, 2.2);
        tongueTop.push(Math.min(up, down + p.tongue * tongueWidth));
    }
    return { x, upper, lower, upperOuter, lowerOuter, teethBottom, tongueTop, extent };
}

/** Height of the opening at the centre (0 for a closed mouth, apart from the thin line). */
export function openingHeight(p) {
    return Math.max(0, p.openTop) + Math.max(0, p.openBottom);
}
