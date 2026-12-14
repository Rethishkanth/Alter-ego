import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef } from 'react';
import { useFrame } from '@react-three/fiber';
import { idlePose } from '../idle.js';
import { buildToonAvatar, updateMouthGeometry } from './buildToonAvatar.js';
import {
    MOUTH_SHAPES,
    amplitudeToMouthWeights,
    followAmplitude,
    blendMouthParams,
    easeMouthWeights,
    normalizeMouthWeights,
    shapeWeights,
    visemeAmplitude,
} from './mouth.js';
import { browPose, createGazeState, speakingNod, stepGaze } from './motion.js';

function prefersReducedMotion() {
    return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
        && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

/**
 * The procedural cartoon avatar.
 *
 * Imperative API (via ref), all safe to call every frame:
 *  - setViseme({aa, ih, ou, ee, oh}): loudness from the audio lip-sync driver; the mouth cycles through
 *    open shapes while it is above zero and closes when it falls to zero.
 *  - setMouthShape(name, weight = 1): hold one of MOUTH_SHAPES at `weight` (the rest closed).
 *  - setMouthWeights({closed, small, ah, ee, oo, fv}): hold an explicit blend.
 *  - releaseMouth(): go back to following setViseme.
 *  - setBlink(left, right): eyelid closure 0..1.
 *
 * @param {{look: {skin: string, hair: string, eyes: string, shirt: string}, forcedMouth?: string | null,
 *   forcedBlink?: number | null, still?: boolean}} props  forcedMouth and forcedBlink are for development screenshots
 */
const ToonAvatar = forwardRef(function ToonAvatar({ look, forcedMouth = null, forcedBlink = null, still }, ref) {
    const avatar = useMemo(() => buildToonAvatar(look), [look]);
    const reducedMotion = useMemo(prefersReducedMotion, []);
    const state = useRef({
        amplitude: 0,
        envelope: 0,
        manual: null,
        weights: normalizeMouthWeights({}),
        blink: [0, 0],
        speaking: 0,
        gaze: createGazeState(),
    });

    useEffect(() => () => avatar.dispose(), [avatar]);

    useEffect(() => {
        state.current.manual = forcedMouth && MOUTH_SHAPES.includes(forcedMouth) ? shapeWeights(forcedMouth) : null;
    }, [forcedMouth]);

    useImperativeHandle(ref, () => ({
        setViseme(weights) {
            state.current.amplitude = visemeAmplitude(weights);
        },
        setMouthShape(name, weight = 1) {
            state.current.manual = shapeWeights(name, weight);
        },
        setMouthWeights(weights) {
            state.current.manual = normalizeMouthWeights(weights);
        },
        releaseMouth() {
            state.current.manual = null;
        },
        setBlink(l, r) {
            state.current.blink[0] = l;
            state.current.blink[1] = r;
        },
    }), []);

    useFrame(({ clock }, rawDelta) => {
        const s = state.current;
        const t = clock.elapsedTime;
        const dt = Math.min(0.1, rawDelta);
        const calm = still ?? reducedMotion;
        const { parts, lid } = avatar;

        // Mouth
        s.envelope = followAmplitude(s.envelope, s.amplitude, dt);
        const target = s.manual || amplitudeToMouthWeights(s.envelope, t);
        easeMouthWeights(s.weights, target, dt, s.manual ? 30 : 22);
        updateMouthGeometry(parts.mouthParts, blendMouthParams(s.weights));

        // Speaking level drives the brows and a light nod.
        const talking = s.envelope > 0.05 ? 1 : 0;
        s.speaking += (talking - s.speaking) * (1 - Math.exp(-dt * 4));

        // Head and body
        const pose = idlePose(t, calm);
        parts.headPivot.rotation.set(
            pose.headX * 1.4 + speakingNod(t, s.speaking, calm),
            pose.headY * 0.9,
            pose.headZ * 2,
        );
        parts.headPivot.position.y = -0.8 + pose.breath * 0.012;
        parts.torso.scale.set(1 + pose.breath * 0.006, 1 + pose.breath * 0.01, 1 + pose.breath * 0.008);

        // Eyes
        if (!calm) stepGaze(s.gaze, t, dt);
        const gx = calm ? 0 : s.gaze.x;
        const gy = calm ? 0 : s.gaze.y;
        parts.eyes.forEach((eye, i) => {
            eye.gaze.rotation.set(-gy, gx, 0);
            const b = Math.min(1, Math.max(0, forcedBlink ?? s.blink[i]));
            eye.lid.rotation.x = lid.open + (lid.shut - lid.open) * b;
            eye.lower.rotation.x = lid.lowerOpen + (lid.lowerShut - lid.lowerOpen) * b;
        });

        // Brows: lift together, inner ends rise a touch more while talking.
        const brow = browPose(t, s.speaking, calm);
        parts.brows.forEach((b, i) => {
            const side = i === 0 ? -1 : 1;
            b.holder.position.y = b.baseY + brow.raise - (s.blink[i] > 0.5 ? 0.01 : 0);
            b.mesh.rotation.z = b.baseTilt - side * brow.tilt;
        });
    });

    return <primitive object={avatar.root} />;
});

export default ToonAvatar;
