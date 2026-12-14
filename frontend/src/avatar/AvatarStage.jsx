import { lazy, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import ErrorBoundary from '../components/ErrorBoundary.jsx';
import { ACTIVE_AVATAR, pickFraming, resolveAvatar, resolveLook } from './avatar.config.js';
import AvatarPoster from './AvatarPoster.jsx';
import LipSyncDriver from './LipSyncDriver.jsx';
import ToonAvatar from './toon/ToonAvatar.jsx';
import { useAvatarFile } from './useAvatarFile.js';

// The VRM loader is only fetched when the VRM fallback is switched on in avatar.config.js.
const AvatarModel = lazy(() => import('./AvatarModel.jsx'));
// The Rocketbox loader (GLTF + meshopt decoder + room environment) is a lazy chunk too.
const RocketboxScene = lazy(() => import('./rocketbox/RocketboxScene.jsx'));

function CameraRig({ config }) {
    const camera = useThree((s) => s.camera);
    const size = useThree((s) => s.size);
    const framing = pickFraming(config, size.height ? size.width / size.height : 1);
    useEffect(() => {
        camera.position.set(...framing.pos);
        camera.lookAt(...framing.target);
        camera.updateProjectionMatrix();
    }, [camera, framing]);
    return null;
}

function Visibility({ onChange }) {
    const invalidate = useThree((s) => s.invalidate);
    useEffect(() => {
        const handler = () => {
            onChange(document.visibilityState !== 'hidden');
            invalidate();
        };
        document.addEventListener('visibilitychange', handler);
        return () => document.removeEventListener('visibilitychange', handler);
    }, [onChange, invalidate]);
    return null;
}

/** Soft studio light for the cartoon avatar: warm key, cool fill from below, a rim from behind. */
function ToonLights() {
    return (
        <>
            <hemisphereLight color="#fff6ee" groundColor="#b4b2bd" intensity={1.35} />
            <directionalLight position={[1.2, 2.2, 2.5]} intensity={1.6} color="#fff3e6" />
            <directionalLight position={[-2, 0.5, 1.5]} intensity={0.45} color="#e6eeff" />
            <directionalLight position={[0, 2, -2.5]} intensity={0.9} color="#ffffff" />
        </>
    );
}

/** Query parameters for screenshots (?mouth=ah, ?eyes=closed). Only honoured in development builds. */
function devParam(name) {
    if (!import.meta.env.DEV || typeof window === 'undefined') return null;
    return new URLSearchParams(window.location.search).get(name);
}

/**
 * @param {{player: object, caption?: string, avatarId?: string, forcedMouth?: string | null}} props
 */
export default function AvatarStage({ player, caption, avatarId = ACTIVE_AVATAR, forcedMouth }) {
    const config = resolveAvatar(avatarId);
    const procedural = config.format === 'procedural';
    const rocketbox = config.format === 'glb';
    // Procedural avatars have no file; a null url skips the existence check.
    const file = useAvatarFile(procedural ? null : config.url);
    const look = useMemo(() => resolveLook(config.look), [config]);
    const mouth = forcedMouth ?? devParam('mouth');
    const eyesShut = devParam('eyes') === 'closed';
    const avatarRef = useRef(null);
    const [visible, setVisible] = useState(true);

    if (!procedural && file === 'missing') return <AvatarPoster />;
    if (!procedural && file === 'loading') return <AvatarPoster caption="Loading avatar..." />;

    return (
        <ErrorBoundary fallback={<AvatarPoster caption="The avatar could not be shown on this device." />}>
            <div className="h-full min-h-[160px] w-full" aria-label={caption || 'Your twin'}>
                <Canvas
                    dpr={[1, 1.5]}
                    flat={procedural}
                    frameloop={visible ? 'always' : 'demand'}
                    camera={{ fov: 30, position: config.framing.face.pos }}
                >
                    {procedural ? <ToonLights /> : rocketbox ? null : (
                        <>
                            <ambientLight intensity={1.2} />
                            <directionalLight position={[1, 2, 2]} intensity={1.5} />
                        </>
                    )}
                    <CameraRig config={config} />
                    <Visibility onChange={setVisible} />
                    <Suspense fallback={null}>
                        {procedural && <ToonAvatar ref={avatarRef} look={look} forcedMouth={mouth} forcedBlink={eyesShut ? 1 : null} />}
                        {rocketbox && <RocketboxScene ref={avatarRef} url={config.url} forcedMouth={mouth} forcedBlink={eyesShut ? 1 : null} />}
                        {!procedural && !rocketbox && <AvatarModel ref={avatarRef} url={config.url} />}
                    </Suspense>
                    <LipSyncDriver avatarRef={avatarRef} player={player} />
                </Canvas>
            </div>
        </ErrorBoundary>
    );
}
