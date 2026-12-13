import { forwardRef, useEffect, useImperativeHandle } from 'react';
import { useFrame, useLoader } from '@react-three/fiber';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { VRMLoaderPlugin, VRMUtils } from '@pixiv/three-vrm';
import { AVATARS, ACTIVE_AVATAR } from './avatar.config.js';

const AvatarModel = forwardRef(function AvatarModel({ url, avatarId = ACTIVE_AVATAR }, ref) {
    const gltf = useLoader(GLTFLoader, url, (loader) => {
        loader.register((parser) => new VRMLoaderPlugin(parser));
    });
    const vrm = gltf.userData.vrm;
    const map = AVATARS[avatarId].visemeMap;

    useEffect(() => {
        if (!vrm) return undefined;
        VRMUtils.rotateVRM0(vrm); // no-op for VRM 1.0 files
        return () => {
            VRMUtils.deepDispose(vrm.scene);
        };
    }, [vrm]);

    useImperativeHandle(ref, () => ({
        setViseme(weights) {
            const em = vrm && vrm.expressionManager;
            if (!em) return;
            for (const key of ['aa', 'ih', 'ou', 'ee', 'oh']) {
                if (map[key]) em.setValue(map[key], weights[key] ?? 0);
            }
        },
        setBlink(l, r) {
            const em = vrm && vrm.expressionManager;
            if (!em) return;
            if (em.getExpression(map.blinkL) || em.getExpression(map.blinkR)) {
                em.setValue(map.blinkL, l);
                em.setValue(map.blinkR, r);
            } else {
                em.setValue('blink', Math.max(l, r)); // files with a single blink preset
            }
        },
    }), [vrm, map]);

    useFrame((_, delta) => {
        if (vrm) vrm.update(delta);
    });

    if (!vrm) return null;
    return <primitive object={vrm.scene} />;
});

export default AvatarModel;
