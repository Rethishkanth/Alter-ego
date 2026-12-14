import { Suspense, useEffect, useMemo, useState } from 'react';
import { Canvas, useLoader, useThree } from '@react-three/fiber';
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { clone as cloneSkinned } from 'three/examples/jsm/utils/SkeletonUtils.js';

// Development-only preview of the Microsoft Rocketbox avatars (MIT, see public/avatars/rocketbox/).
// Routed only in development builds (see App.jsx). Query parameters:
//   ?model=female|male|both   which avatar (default both)
//   ?viseme=viseme_aa         force one morph target (any name in the file), ?weight=0.8 (default 1)
//   ?close=1                  face close-up instead of head and shoulders
//   ?grid=1                   one row per model, one column per entry in ?visemes=a,b,c
//   ?frame=360                lay the page out at this width in px
// Every canvas sets data-ready="1" on its figure once the model has loaded and drawn.

const MODELS = {
    female: '/avatars/rocketbox/female.glb',
    male: '/avatars/rocketbox/male.glb',
};
const DEFAULT_GRID = ['rest', 'viseme_aa', 'viseme_O', 'viseme_E', 'viseme_FF', 'viseme_PP'];
const QUICK = ['rest', 'viseme_aa', 'viseme_O', 'viseme_E', 'viseme_FF', 'viseme_PP', 'viseme_U', 'viseme_I', 'jawOpen', 'mouthSmileLeft', 'eyeBlinkLeft'];

function configureLoader(loader) {
    loader.setMeshoptDecoder(MeshoptDecoder);
}

/** Soft image-based light from three's procedural RoomEnvironment (no file download). */
function SoftEnvironment() {
    const gl = useThree((s) => s.gl);
    const scene = useThree((s) => s.scene);
    useEffect(() => {
        const pmrem = new THREE.PMREMGenerator(gl);
        const room = new RoomEnvironment();
        const target = pmrem.fromScene(room, 0.04);
        scene.environment = target.texture;
        scene.environmentIntensity = 0.45;
        scene.background = new THREE.Color('#e9e6e1');
        return () => {
            scene.environment = null;
            scene.background = null;
            target.dispose();
            room.dispose();
            pmrem.dispose();
        };
    }, [gl, scene]);
    return null;
}

function StudioLights() {
    return (
        <>
            <hemisphereLight color="#f4f1ec" groundColor="#5c5a60" intensity={0.5} />
            {/* key: warm, front-left and above */}
            <directionalLight position={[-1.2, 2.0, 2.2]} intensity={2.2} color="#fff1e2" />
            {/* fill: cool, front-right, low */}
            <directionalLight position={[1.6, 0.6, 1.6]} intensity={0.7} color="#e4ecff" />
            {/* rim: from behind and above */}
            <directionalLight position={[0.6, 2.2, -2.4]} intensity={1.6} color="#ffffff" />
        </>
    );
}

function applyMorph(root, name, weight) {
    let found = false;
    root.traverse((obj) => {
        if (!obj.morphTargetDictionary || !obj.morphTargetInfluences) return;
        obj.morphTargetInfluences.fill(0);
        const index = obj.morphTargetDictionary[name];
        if (index !== undefined) {
            obj.morphTargetInfluences[index] = weight;
            found = true;
        }
    });
    return found;
}

function describe(root) {
    root.updateMatrixWorld(true);
    const box = new THREE.Box3();
    let triangles = 0;
    root.traverse((obj) => {
        if (!obj.isMesh) return;
        const g = obj.geometry;
        triangles += (g.index ? g.index.count : g.attributes.position.count) / 3;
        // Skinned meshes: expand by the bind-pose vertices transformed by the skeleton.
        if (obj.isSkinnedMesh) {
            obj.computeBoundingBox();
            box.union(obj.boundingBox.clone().applyMatrix4(obj.matrixWorld));
        } else {
            box.expandByObject(obj);
        }
    });
    const head = root.getObjectByName('Head');
    const neck = root.getObjectByName('Bip01_Neck');
    const leftEye = root.getObjectByName('Bip01_LEye');
    const rightEye = root.getObjectByName('Bip01_REye');
    const p = (o) => (o ? o.getWorldPosition(new THREE.Vector3()).toArray().map((v) => +v.toFixed(4)) : null);
    return {
        triangles,
        bboxMin: box.min.toArray().map((v) => +v.toFixed(4)),
        bboxMax: box.max.toArray().map((v) => +v.toFixed(4)),
        head: p(head),
        neck: p(neck),
        leftEye: p(leftEye),
        rightEye: p(rightEye),
    };
}

function Rocketbox({ model, morph, weight, close, onReady }) {
    const gltf = useLoader(GLTFLoader, MODELS[model], configureLoader);
    // One cloned scene per canvas: the cached gltf.scene can only live in one scene graph.
    const scene = useMemo(() => {
        const copy = cloneSkinned(gltf.scene);
        // The skinned bounding spheres come out in the quantised source units (cm), so three's
        // frustum test culls the whole body. The avatar is always in view here; skip the test.
        copy.traverse((obj) => {
            if (obj.isMesh) obj.frustumCulled = false;
        });
        return copy;
    }, [gltf]);
    const camera = useThree((s) => s.camera);
    const invalidate = useThree((s) => s.invalidate);
    const getState = useThree((s) => s.get);
    const info = useMemo(() => describe(scene), [scene]);

    useEffect(() => {
        // Handle for inspection from the console: window.__rocketboxDebug.female.get()
        window.__rocketboxDebug = { ...window.__rocketboxDebug, [model]: { get: getState, root: scene } };
    }, [model, getState, scene]);

    useEffect(() => {
        const found = applyMorph(scene, morph, weight) || morph === 'rest';
        // Frame from the eye midpoint, which sits on the face; fall back to the head bone.
        const eyes = info.leftEye && info.rightEye
            ? new THREE.Vector3(...info.leftEye).add(new THREE.Vector3(...info.rightEye)).multiplyScalar(0.5)
            : new THREE.Vector3(...(info.head || [0, 1.6, 0]));
        const target = close ? eyes.clone().add(new THREE.Vector3(0, -0.04, 0)) : eyes.clone().add(new THREE.Vector3(0, -0.15, 0));
        const distance = close ? 0.62 : 1.75;
        camera.position.set(target.x, target.y + (close ? 0.01 : 0.05), target.z + distance);
        camera.lookAt(target);
        camera.updateProjectionMatrix();
        invalidate();
        const id = requestAnimationFrame(() => requestAnimationFrame(() => onReady({ ...info, morph, morphFound: found })));
        return () => cancelAnimationFrame(id);
    }, [scene, morph, weight, close, camera, invalidate, info, onReady]);

    return <primitive object={scene} />;
}

function Cell({ model, morph, weight, close, label, className }) {
    const [ready, setReady] = useState(null);
    useEffect(() => {
        if (!ready) return;
        window.__rocketbox = window.__rocketbox || {};
        window.__rocketbox[`${model}:${morph}`] = ready;
    }, [ready, model, morph]);
    return (
        <figure className="flex flex-col gap-1" data-ready={ready ? '1' : '0'}>
            <figcaption className="text-sm font-medium">
                {label}
                {ready && !ready.morphFound ? ' (morph not found)' : ''}
            </figcaption>
            <div className={`overflow-hidden rounded-lg border border-border bg-muted ${className}`}>
                <Canvas
                    dpr={1}
                    frameloop="demand"
                    gl={{ antialias: true, preserveDrawingBuffer: true, powerPreference: 'low-power' }}
                    camera={{ fov: 22, near: 0.05, far: 20, position: [0, 1.5, 1.5] }}
                >
                    <SoftEnvironment />
                    <StudioLights />
                    <Suspense fallback={null}>
                        <Rocketbox model={model} morph={morph} weight={weight} close={close} onReady={setReady} />
                    </Suspense>
                </Canvas>
            </div>
        </figure>
    );
}

export default function RocketboxDevPage() {
    const params = new URLSearchParams(window.location.search);
    const modelParam = params.get('model') || 'both';
    const models = modelParam === 'both' ? Object.keys(MODELS) : Object.keys(MODELS).filter((m) => m === modelParam);
    const weight = Math.min(1, Math.max(0, Number(params.get('weight') ?? 1)));
    const close = params.get('close') === '1';
    const frame = params.get('frame');
    const [morph, setMorph] = useState(params.get('viseme') || 'rest');
    const pageStyle = frame ? { width: `${Number(frame)}px` } : undefined;

    if (params.get('grid') === '1') {
        const list = params.get('visemes') ? params.get('visemes').split(',') : DEFAULT_GRID;
        return (
            <main className="min-h-screen bg-background p-3" style={pageStyle}>
                <div className="grid gap-2" style={{ gridTemplateColumns: `repeat(${list.length}, minmax(0, 1fr))` }}>
                    {models.flatMap((model) => list.map((name) => (
                        <Cell
                            key={`${model}-${name}`}
                            model={model}
                            morph={name}
                            weight={weight}
                            close={close}
                            label={`${model} ${name}`}
                            className="aspect-[4/5]"
                        />
                    )))}
                </div>
            </main>
        );
    }

    return (
        <main className="min-h-screen bg-background p-4" style={pageStyle}>
            <div className="flex flex-col gap-3">
                <h1 className="text-lg font-medium">Rocketbox preview: {morph}</h1>
                <div className={`grid gap-3 ${models.length > 1 && !frame ? 'grid-cols-2' : 'grid-cols-1'}`}>
                    {models.map((model) => (
                        <Cell key={model} model={model} morph={morph} weight={weight} close={close} label={model} className="aspect-[4/5]" />
                    ))}
                </div>
                <div className="flex flex-wrap gap-2">
                    {QUICK.map((name) => (
                        <button
                            key={name}
                            type="button"
                            onClick={() => setMorph(name)}
                            className={`min-h-9 rounded-md border px-3 text-sm ${morph === name ? 'border-foreground' : 'border-input'}`}
                        >
                            {name}
                        </button>
                    ))}
                </div>
            </div>
        </main>
    );
}
