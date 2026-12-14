import { useEffect } from 'react';
import { useThree } from '@react-three/fiber';
import { PMREMGenerator } from 'three';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';

/** Soft studio light: built-in room environment (no file), warm key, cool fill, rim from behind. */
export default function RocketboxLights() {
    const gl = useThree((s) => s.gl);
    const scene = useThree((s) => s.scene);
    useEffect(() => {
        const pmrem = new PMREMGenerator(gl);
        const room = new RoomEnvironment();
        const target = pmrem.fromScene(room, 0.04);
        scene.environment = target.texture;
        scene.environmentIntensity = 0.45;
        return () => {
            scene.environment = null;
            target.dispose();
            room.dispose();
            pmrem.dispose();
        };
    }, [gl, scene]);
    return (
        <>
            <hemisphereLight color="#f4f1ec" groundColor="#5c5a60" intensity={0.5} />
            <directionalLight position={[-1.2, 2.0, 2.2]} intensity={2.2} color="#fff1e2" />
            <directionalLight position={[1.6, 0.6, 1.6]} intensity={0.7} color="#e4ecff" />
            <directionalLight position={[0.6, 2.2, -2.4]} intensity={1.6} color="#ffffff" />
        </>
    );
}
