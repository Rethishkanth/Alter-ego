import { useEffect, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { bandEnergiesToVisemes, createLipSyncState, nextBlinkDelayMs, proceduralViseme } from './visemes.js';

const BLINK_MS = 150;
const SETTLE_FRAMES = 30; // frames after playback ends before the mouth counts as "silent" (release ramp)

/**
 * Drives the avatar mouth from the audio player and schedules blinks. Renders nothing.
 * @param {{avatarRef: {current: {setViseme: Function, setBlink: Function} | null},
 *   player: {analyser: AnalyserNode | null, playing: boolean, source: string | null}}} props
 */
export default function LipSyncDriver({ avatarRef, player }) {
    const stateRef = useRef(createLipSyncState());
    const bufferRef = useRef(null);
    const blinkRef = useRef({ nextAt: 0, startedAt: -1 });
    const debugRef = useRef({ lastAa: 0, maxAaDuringPlayback: 0, maxAaWhileSilent: 0 });
    const silentFramesRef = useRef(0);
    const playerRef = useRef(player);

    useEffect(() => {
        playerRef.current = player;
    });

    useEffect(() => {
        if (import.meta.env.DEV) window.__alteregoLipSync = debugRef.current;
        return () => {
            if (import.meta.env.DEV) delete window.__alteregoLipSync;
        };
    }, []);

    useFrame(({ clock }) => {
        const avatar = avatarRef.current;
        if (!avatar) return;
        const { analyser, playing, source } = playerRef.current;
        const state = stateRef.current;
        const t = clock.elapsedTime;
        let weights;
        if (playing && source === 'server' && analyser) {
            if (!bufferRef.current || bufferRef.current.length !== analyser.frequencyBinCount) {
                bufferRef.current = new Uint8Array(analyser.frequencyBinCount);
            }
            analyser.getByteFrequencyData(bufferRef.current);
            weights = bandEnergiesToVisemes(bufferRef.current, analyser.context.sampleRate, analyser.fftSize, state);
        } else if (playing && source === 'browser') {
            weights = proceduralViseme(t, true);
        } else {
            // ease everything to zero
            weights = bandEnergiesToVisemes(new Uint8Array(0), 48000, 1024, state);
            state.max = 1e-3;
        }
        avatar.setViseme(weights);

        const debug = debugRef.current;
        debug.lastAa = weights.aa;
        if (playing) debug.maxAaDuringPlayback = Math.max(debug.maxAaDuringPlayback, weights.aa);
        else if (silentFramesRef.current > SETTLE_FRAMES) debug.maxAaWhileSilent = Math.max(debug.maxAaWhileSilent, weights.aa);
        silentFramesRef.current = playing ? 0 : silentFramesRef.current + 1;

        const blink = blinkRef.current;
        const ms = t * 1000;
        if (blink.nextAt === 0) blink.nextAt = ms + nextBlinkDelayMs();
        if (blink.startedAt < 0 && ms >= blink.nextAt) blink.startedAt = ms;
        if (blink.startedAt >= 0) {
            const p = (ms - blink.startedAt) / BLINK_MS;
            if (p >= 1) {
                avatar.setBlink(0, 0);
                blink.startedAt = -1;
                blink.nextAt = ms + nextBlinkDelayMs();
            } else {
                const v = Math.sin(Math.PI * p);
                avatar.setBlink(v, v);
            }
        }
    });

    return null;
}
