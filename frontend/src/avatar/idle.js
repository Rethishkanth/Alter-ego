// Subtle idle motion for the avatar: slow breathing and a slight head sway. Pure functions so they can be tested.
// Angles are in radians and small on purpose; the arms rest down instead of the T-pose.

export const ARM_REST = 1.15; // radians the upper arms are lowered from the T-pose

/** Pose for time `t` (seconds). With `still` (reduced motion) the pose is fixed and has no sway. */
export function idlePose(t, still = false) {
    if (still) {
        return { breath: 0, spineX: 0, chestX: 0, headX: 0, headY: 0, headZ: 0, shoulder: 0 };
    }
    const breath = Math.sin(t * 1.5); // about 4 s per breath
    return {
        breath,
        spineX: breath * 0.006,
        chestX: breath * 0.012,
        headX: Math.sin(t * 0.7 + 1) * 0.015,
        headY: Math.sin(t * 0.43) * 0.05,
        headZ: Math.sin(t * 0.31 + 2) * 0.02,
        shoulder: breath * 0.008,
    };
}
