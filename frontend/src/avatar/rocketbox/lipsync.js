// Amplitude-driven lip-sync for the Rocketbox avatar. Pure functions, no three.js, so they can be tested.
//
// The audio driver only gives loudness (see ../LipSyncDriver.jsx). While the voice is loud this module
// cycles plausibly through a handful of Oculus visemes and blends between them smoothly; when the
// voice stops, every weight eases to zero. This is not a phoneme timeline: the shapes do not match
// the words. A later phase can replace pickViseme() with timed visemes from the TTS engine.

/** Morph targets used for speech, most frequent first. */
export const SPEECH_VISEMES = ['viseme_aa', 'viseme_E', 'viseme_O', 'viseme_I', 'viseme_U', 'viseme_PP', 'viseme_FF'];

/** Shape cycle: open vowels dominate, closed and lip-teeth shapes come up now and then. */
export const VISEME_CYCLE = [
    'viseme_aa', 'viseme_E', 'viseme_O', 'viseme_aa', 'viseme_I', 'viseme_PP',
    'viseme_aa', 'viseme_U', 'viseme_E', 'viseme_FF', 'viseme_O', 'viseme_aa',
];

/** Seconds each shape is held before the next one becomes the target. */
export const SLOT_SECONDS = 0.13;

/** After the voice stops the mouth is fully closed within this many seconds. */
export const CLOSE_WITHIN_S = 0.2;

const FOLLOW_ATTACK = 28; // 1/s, loudness envelope rising
const FOLLOW_RELEASE = 30; // 1/s, loudness envelope falling
const BLEND_RATE = 28; // 1/s, per-viseme weight easing
const SNAP = 0.01; // weights below this when the target is zero become exactly zero
const GATE = 0.05; // envelopes below this count as silence
const MAX_WEIGHT = 0.9; // a viseme at full volume never reaches 1, which looks rubbery on this rig

/** Which viseme is the target at time `t` (seconds). Deterministic, so it is testable. */
export function pickViseme(t) {
    const slot = Math.max(0, Math.floor(t / SLOT_SECONDS));
    // Skip a step now and then so the cycle does not feel like a loop.
    const index = (slot + Math.floor(slot / 7)) % VISEME_CYCLE.length;
    return VISEME_CYCLE[index];
}

export function createLipSyncState() {
    const weights = {};
    for (const name of SPEECH_VISEMES) weights[name] = 0;
    return { envelope: 0, weights };
}

function approach(prev, target, rate, dt) {
    const next = prev + (target - prev) * (1 - Math.exp(-Math.max(0, dt) * rate));
    return target === 0 && next < SNAP ? 0 : next;
}

/**
 * Advance the mouth by `dt` seconds. Mutates `state` and returns `state.weights`.
 * @param {{envelope: number, weights: Record<string, number>}} state
 * @param {number} amplitude loudness 0..1 (0 when silent)
 * @param {number} t clock time in seconds, used to choose the viseme
 * @param {number} dt seconds since the last call
 */
export function stepLipSync(state, amplitude, t, dt) {
    const input = Math.max(0, Math.min(1, amplitude || 0));
    state.envelope = approach(state.envelope, input, input > state.envelope ? FOLLOW_ATTACK : FOLLOW_RELEASE, dt);
    const current = pickViseme(t);
    // Soft sounds do not open the mouth wide: scale and ease the curve.
    const level = state.envelope < GATE ? 0 : Math.min(MAX_WEIGHT, Math.pow(state.envelope, 0.8) * 1.05);
    for (const name of SPEECH_VISEMES) {
        const target = name === current ? level : 0;
        state.weights[name] = approach(state.weights[name] ?? 0, target, BLEND_RATE, dt);
    }
    return state.weights;
}

/** Shorthand names accepted for a held mouth, e.g. ?mouth=ah in development. Includes the toon avatar names. */
const ALIASES = {
    aa: 'viseme_aa', ah: 'viseme_aa', a: 'viseme_aa',
    e: 'viseme_E', ee: 'viseme_E',
    i: 'viseme_I', ih: 'viseme_I',
    o: 'viseme_O', oh: 'viseme_O',
    u: 'viseme_U', oo: 'viseme_U', ou: 'viseme_U',
    pp: 'viseme_PP', mm: 'viseme_PP',
    ff: 'viseme_FF', fv: 'viseme_FF',
    small: 'viseme_E',
};

/** Names for the dev page buttons. */
export const MOUTH_NAMES = ['closed', 'aa', 'E', 'I', 'O', 'U', 'PP', 'FF'];

/**
 * Morph weights for a held mouth. Accepts 'aa', 'ah', 'E', 'viseme_O', 'closed' and so on.
 * Unknown names and 'closed' give an empty map (all visemes at zero).
 * @returns {Record<string, number>}
 */
export function shapeWeights(name, weight = 1) {
    if (typeof name !== 'string') return {};
    const key = name.trim();
    const morph = SPEECH_VISEMES.includes(key) ? key : ALIASES[key.toLowerCase()];
    return morph ? { [morph]: Math.max(0, Math.min(1, weight)) } : {};
}

/** Ease `current` (a name -> weight map) toward `target` (missing names count as 0). Mutates `current`. */
export function easeToward(current, target, dt, rate = BLEND_RATE) {
    for (const name of new Set([...Object.keys(current), ...Object.keys(target)])) {
        current[name] = approach(current[name] ?? 0, target[name] ?? 0, rate, dt);
    }
    return current;
}

/** Loudness from the VRM-style weights the lip-sync driver produces ({aa, ih, ou, ee, oh}). */
export function loudness(weights) {
    if (!weights) return 0;
    let max = 0;
    for (const key of ['aa', 'ih', 'ou', 'ee', 'oh']) {
        const v = weights[key];
        if (typeof v === 'number' && v > max) max = v;
    }
    return Math.min(1, max);
}
