import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef } from 'react';
import { useFrame, useLoader } from '@react-three/fiber';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { idlePose } from '../idle.js';
import { browPose, createGazeState, speakingNod, stepGaze } from '../toon/motion.js';
import {
    SPEECH_VISEMES,
    createLipSyncState,
    easeToward,
    loudness,
    shapeWeights,
    stepLipSync,
} from './lipsync.js';
import { applyWorldRotation, lowerArms } from './pose.js';

// Microsoft Rocketbox "business male 01" (MIT, see public/avatars/rocketbox/). This file is only
// loaded lazily from AvatarStage, so the GLTF loader and meshopt decoder stay out of the entry chunk.

/** How far the upper arms are swung toward the body. The file is in an A-pose with arms out at about 45 degrees. */
export const ARM_LOWER_DEGREES = 40;

// eyeLook morph weight at the largest gaze angle. The morphs are strong on this rig: above about 0.2 the eyes roll.
const EYE_LOOK_X = 0.18;
const EYE_LOOK_Y = 0.08;

function configureLoader(loader) {
    loader.setMeshoptDecoder(MeshoptDecoder);
}

function prefersReducedMotion() {
    return typeof window !== 'undefined' && typeof window.matchMedia === 'function'
        && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

const clamp01 = (v) => Math.min(1, Math.max(0, v || 0));

/**
 * The Rocketbox male avatar, for the chat stage.
 *
 * Imperative API (via ref), same shape as the toon avatar and safe to call every frame:
 *  - setViseme({aa, ih, ou, ee, oh}): loudness from the audio lip-sync driver; the mouth cycles through
 *    visemes while it is above zero and closes within 0.2 s of silence.
 *  - setMouthShape(name, weight = 1) / setMouthWeights({viseme_aa: 0.5, ...}): hold a mouth.
 *  - releaseMouth(): go back to following setViseme.
 *  - setBlink(left, right): eyelid closure 0..1.
 *
 * @param {{url: string, forcedMouth?: string | null, forcedBlink?: number | null, still?: boolean}} props
 *   forcedMouth and forcedBlink are for development screenshots.
 */
const RocketboxAvatar = forwardRef(function RocketboxAvatar({ url, forcedMouth = null, forcedBlink = null, still }, ref) {
    const gltf = useLoader(GLTFLoader, url, configureLoader);
    const reducedMotion = useMemo(prefersReducedMotion, []);
    const rig = useMemo(() => {
        const scene = cloneSkinned(gltf.scene);
        const meshes = [];
        scene.traverse((obj) => {
            if (!obj.isMesh) return;
            // Meshopt-quantised skinned meshes report bounds in source units, so the frustum test
            // would cull the whole avatar. It is always in view, so skip the test.
            obj.frustumCulled = false;
            if (obj.morphTargetDictionary && obj.morphTargetInfluences) meshes.push(obj);
        });
        lowerArms(scene, ARM_LOWER_DEGREES);
        const bone = (name) => scene.getObjectByName(name) || null;
        const rest = (b) => (b ? b.quaternion.clone() : null);
        const head = bone('Head');
        const neck = bone('Bip01_Neck');
        const spine = bone('Bip01_Spine2') || bone('Bip01_Spine1');
        return {
            scene,
            meshes,
            head,
            neck,
            spine,
            headRest: rest(head),
            neckRest: rest(neck),
            spineRest: rest(spine),
        };
    }, [gltf]);

    const state = useRef({
        amplitude: 0,
        manual: null,
        lip: createLipSyncState(),
        held: {},
        blink: [0, 0],
        speaking: 0,
        gaze: createGazeState(),
        values: {},
    });

    useEffect(() => {
        state.current.manual = forcedMouth ? shapeWeights(forcedMouth) : null;
    }, [forcedMouth]);

    useEffect(() => {
        // Never leave the model's morphs in a stale state if the component is reused.
        const { meshes } = rig;
        return () => meshes.forEach((m) => m.morphTargetInfluences.fill(0));
    }, [rig]);

    useImperativeHandle(ref, () => ({
        setViseme(weights) {
            state.current.amplitude = loudness(weights);
        },
        setMouthShape(name, weight = 1) {
            state.current.manual = shapeWeights(name, weight);
        },
        setMouthWeights(weights) {
            const out = {};
            for (const [k, v] of Object.entries(weights || {})) out[k] = clamp01(v);
            state.current.manual = out;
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

        // Mouth: a held shape wins, otherwise follow the loudness.
        const values = s.values;
        for (const k of Object.keys(values)) values[k] = 0;
        if (s.manual) {
            // Reset the speech state so releasing the mouth starts from closed.
            s.lip.envelope = 0;
            easeToward(s.held, s.manual, dt, 30);
            for (const [k, v] of Object.entries(s.held)) values[k] = v;
        } else {
            easeToward(s.held, {}, dt, 30);
            const weights = stepLipSync(s.lip, s.amplitude, t, dt);
            for (const name of SPEECH_VISEMES) values[name] = weights[name];
            for (const [k, v] of Object.entries(s.held)) values[k] = Math.max(values[k] || 0, v);
        }

        // Speaking level drives the brows and a light nod.
        const talking = s.lip.envelope > 0.05 ? 1 : 0;
        s.speaking += (talking - s.speaking) * (1 - Math.exp(-dt * 4));

        // Eyes: blink, brows, small gaze darts.
        const lidL = clamp01(forcedBlink ?? s.blink[0]);
        const lidR = clamp01(forcedBlink ?? s.blink[1]);
        values.eyeBlinkLeft = lidL;
        values.eyeBlinkRight = lidR;
        const brow = browPose(t, s.speaking, calm);
        values.browInnerUp = clamp01(brow.raise * 12 + brow.tilt * 2);
        if (!calm) {
            stepGaze(s.gaze, t, dt);
            const gx = (s.gaze.x / 0.12) * EYE_LOOK_X;
            const gy = (s.gaze.y / 0.07) * EYE_LOOK_Y;
            values.eyeLookOutLeft = Math.max(0, gx);
            values.eyeLookInRight = Math.max(0, gx);
            values.eyeLookInLeft = Math.max(0, -gx);
            values.eyeLookOutRight = Math.max(0, -gx);
            values.eyeLookUpLeft = values.eyeLookUpRight = Math.max(0, gy);
            values.eyeLookDownLeft = values.eyeLookDownRight = Math.max(0, -gy);
        }

        for (const mesh of rig.meshes) {
            const dict = mesh.morphTargetDictionary;
            const infl = mesh.morphTargetInfluences;
            for (const name of Object.keys(values)) {
                const index = dict[name];
                if (index !== undefined) infl[index] = values[name];
            }
        }

        if (import.meta.env.DEV) {
            // For screenshots and inspection: the morph weights being applied, and a ready flag after the first frame.
            window.__rocketboxMorphs = values;
            window.__rocketboxFrames = (window.__rocketboxFrames || 0) + 1;
        }

        // Body: a slow breath in the spine, a small sway in the head and neck.
        const pose = idlePose(t, calm);
        const nod = speakingNod(t, s.speaking, calm);
        rig.scene.updateMatrixWorld(true);
        if (rig.spine) applyWorldRotation(rig.spine, rig.spineRest, pose.spineX * 2, 0, 0);
        if (rig.neck) applyWorldRotation(rig.neck, rig.neckRest, (pose.headX + nod) * 0.4, pose.headY * 0.35, pose.headZ * 0.4);
        if (rig.head) applyWorldRotation(rig.head, rig.headRest, (pose.headX + nod) * 0.7, pose.headY * 0.65, pose.headZ * 0.6);
    });

    return <primitive object={rig.scene} />;
});

export default RocketboxAvatar;

