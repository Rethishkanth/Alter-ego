import { forwardRef } from 'react';
import RocketboxAvatar from './RocketboxAvatar.jsx';
import RocketboxLights from './RocketboxLights.jsx';

/** Lights plus the avatar, as one lazy chunk for AvatarStage. Forwards the avatar's imperative API. */
const RocketboxScene = forwardRef(function RocketboxScene(props, ref) {
    return (
        <>
            <RocketboxLights />
            <RocketboxAvatar ref={ref} {...props} />
        </>
    );
});

export default RocketboxScene;
