const ATTACK = 0.5;
const RELEASE = 0.15;
const GATE = 0.08;
const MAX_DECAY = 0.995;

export function createLipSyncState() {
    return { max: 1e-3, weights: { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 } };
}

function bandAverage(freq, sampleRate, fftSize, lo, hi) {
    const binHz = sampleRate / fftSize;
    const start = Math.max(0, Math.floor(lo / binHz));
    const end = Math.min(freq.length - 1, Math.ceil(hi / binHz));
    if (end < start) return 0;
    let sum = 0;
    for (let i = start; i <= end; i += 1) sum += freq[i];
    return sum / (end - start + 1) / 255;
}

function smooth(prev, target) {
    const rate = target > prev ? ATTACK : RELEASE;
    const next = prev + (target - prev) * rate;
    return Math.min(1, Math.max(0, next));
}

/**
 * Map analyser frequency data to viseme weights. Mutates and returns state.weights.
 * @param {Uint8Array} freq
 * @param {number} sampleRate
 * @param {number} fftSize
 * @param {{max: number, weights: Record<string, number>}} state
 */
export function bandEnergiesToVisemes(freq, sampleRate, fftSize, state) {
    const low = bandAverage(freq, sampleRate, fftSize, 200, 800);
    const mid = bandAverage(freq, sampleRate, fftSize, 800, 2000);
    const high = bandAverage(freq, sampleRate, fftSize, 2000, 4000);
    state.max = Math.max(state.max * MAX_DECAY, low, mid, high, 1e-3);
    const norm = (v) => {
        const n = v / state.max;
        return n < GATE ? 0 : Math.min(1, n);
    };
    const targets = {
        ou: norm(low),
        oh: norm(low),
        aa: norm(mid),
        ee: norm(high),
        ih: norm(high),
    };
    for (const key of Object.keys(targets)) {
        state.weights[key] = smooth(state.weights[key] ?? 0, targets[key]);
    }
    return state.weights;
}

export function proceduralViseme(tSeconds, speaking) {
    const weights = { aa: 0, ih: 0, ou: 0, ee: 0, oh: 0 };
    if (speaking) {
        weights.aa = 0.4 + 0.3 * Math.sin(2 * Math.PI * 8 * tSeconds);
    }
    return weights;
}

export function nextBlinkDelayMs(rand = Math.random) {
    return 2500 + rand() * 3500;
}
