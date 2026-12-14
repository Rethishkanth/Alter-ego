import { Suspense, useEffect, useRef, useState } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import ErrorBoundary from '../components/ErrorBoundary.jsx';
import { ACTIVE_AVATAR, AVATARS, pickFraming } from './avatar.config.js';
import AvatarModel from './AvatarModel.jsx';
import AvatarPoster from './AvatarPoster.jsx';
import LipSyncDriver from './LipSyncDriver.jsx';
import { useAvatarFile } from './useAvatarFile.js';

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

export default function AvatarStage({ player, caption }) {
    const config = AVATARS[ACTIVE_AVATAR];
    const file = useAvatarFile(config.url);
    const avatarRef = useRef(null);
    const [visible, setVisible] = useState(true);

    if (file === 'missing') return <AvatarPoster />;
    if (file === 'loading') return <AvatarPoster caption="Loading avatar..." />;

    return (
        <ErrorBoundary fallback={<AvatarPoster caption="The avatar could not be shown on this device." />}>
            <div className="h-full min-h-[160px] w-full" aria-label={caption || 'Your twin'}>
                <Canvas
                    dpr={[1, 1.5]}
                    frameloop={visible ? 'always' : 'demand'}
                    camera={{ fov: 30, position: config.framing.face.pos }}
                >
                    <ambientLight intensity={1.2} />
                    <directionalLight position={[1, 2, 2]} intensity={1.5} />
                    <CameraRig config={config} />
                    <Visibility onChange={setVisible} />
                    <Suspense fallback={null}>
                        <AvatarModel ref={avatarRef} url={config.url} />
                    </Suspense>
                    <LipSyncDriver avatarRef={avatarRef} player={player} />
                </Canvas>
            </div>
        </ErrorBoundary>
    );
}
