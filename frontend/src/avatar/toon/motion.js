// Face motion for the procedural avatar: blinks, eye darts and brows. Pure functions so they can be tested.
// Times are in milliseconds for blinks and seconds elsewhere, matching how each is used.

export const BLINK_CLOSE_MS = 70;
export const BLINK_HOLD_MS = 40;
export const BLINK_OPEN_MS = 120;
export const BLINK_TOTAL_MS = BLINK_CLOSE_MS + BLINK_HOLD_MS + BLINK_OPEN_MS;
export const BLINK_MIN_GAP_MS = 2200;
export const BLINK_MAX_GAP_MS = 5600;
const DOUBLE_BLINK_CHANCE = 0.18;
const DOUBLE_BLINK_GAP_MS = 140;

/** Eyelid closure (0 open, 1 shut) `ms` after a blink starts. Fast close, short hold, slower open. */
export function blinkAmount(ms) {
    if (ms < 0 || ms >= BLINK_TOTAL_MS) return 0;
    if (ms < BLINK_CLOSE_MS) {
        const p = ms / BLINK_CLOSE_MS;
        return p * p * (3 - 2 * p);
    }
    if (ms < BLINK_CLOSE_MS + BLINK_HOLD_MS) return 1;
    const p = (ms - BLINK_CLOSE_MS - BLINK_HOLD_MS) / BLINK_OPEN_MS;
    return 1 - p * p * (3 - 2 * p);
}

/** Delay before the next blink, in ms. */
export function nextBlinkGapMs(rand = Math.random) {
    return BLINK_MIN_GAP_MS + rand() * (BLINK_MAX_GAP_MS - BLINK_MIN_GAP_MS);
}

export function createBlinkState() {
    return { nextAt: -1, startedAt: -1 };
}

/**
 * Advance the blink schedule to time `ms` and return the eyelid closure for this frame.
 * Mutates `state`. The first call schedules the first blink.
 */
export function stepBlink(state, ms, rand = Math.random) {
    if (state.nextAt < 0) state.nextAt = ms + nextBlinkGapMs(rand);
    if (state.startedAt < 0 && ms >= state.nextAt) state.startedAt = ms;
    if (state.startedAt < 0) return 0;
    const since = ms - state.startedAt;
    if (since >= BLINK_TOTAL_MS) {
        state.startedAt = -1;
        state.nextAt = ms + (rand() < DOUBLE_BLINK_CHANCE ? DOUBLE_BLINK_GAP_MS : nextBlinkGapMs(rand));
        return 0;
    }
    return blinkAmount(since);
}

/** Small eye darts: pick a new gaze point every so often and glide to it. Angles in radians. */
export function createGazeState() {
    return { x: 0, y: 0, targetX: 0, targetY: 0, nextAt: 0 };
}

export const GAZE_MAX_X = 0.12;
export const GAZE_MAX_Y = 0.07;

export function stepGaze(state, t, dt, rand = Math.random) {
    if (t >= state.nextAt) {
        // Mostly look at the viewer, sometimes glance a little aside.
        const aside = rand() < 0.35;
        state.targetX = (rand() * 2 - 1) * (aside ? GAZE_MAX_X : GAZE_MAX_X * 0.3);
        state.targetY = (rand() * 2 - 1) * (aside ? GAZE_MAX_Y : GAZE_MAX_Y * 0.3);
        state.nextAt = t + 0.6 + rand() * 2.2;
    }
    const k = 1 - Math.exp(-Math.max(0, dt) * 25); // darts are quick
    state.x += (state.targetX - state.x) * k;
    state.y += (state.targetY - state.y) * k;
    return state;
}

/**
 * Brow pose. `speaking` is 0..1. Brows lift a little now and then while talking.
 * @returns {{raise: number, tilt: number}} raise in head radii (positive is up), tilt in radians
 */
export function browPose(t, speaking, still = false) {
    if (still) return { raise: 0, tilt: 0 };
    const idle = Math.sin(t * 0.5) * 0.004;
    const s = Math.max(0, Math.min(1, speaking));
    // Two slow waves give an uneven rhythm of lifts, about one every 1.5 to 3 seconds.
    const wave = Math.max(0, Math.sin(t * 2.3) * 0.6 + Math.sin(t * 0.9 + 1.3) * 0.6 - 0.2);
    return { raise: idle + s * wave * 0.035, tilt: s * wave * 0.06 };
}

/** Extra head motion while speaking: a light nod in time with speech. Radians. */
export function speakingNod(t, speaking, still = false) {
    if (still) return 0;
    const s = Math.max(0, Math.min(1, speaking));
    return s * (Math.sin(t * 3.1) * 0.02 + Math.sin(t * 1.7 + 0.5) * 0.015);
}
