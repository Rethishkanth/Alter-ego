// The visemeMap uses the VRM 1.0 expression names. three-vrm converts VRM 0.x presets
// (a, i, u, e, o, blink_l, blink_r) to these names when it loads a VRM 0.x file.
export const AVATARS = {
    twin: {
        format: 'vrm',
        url: '/avatars/twin.vrm',
        framing: {
            face: { pos: [0, 1.45, 1.7], target: [0, 1.35, 0] },
            body: { pos: [0, 1.1, 2.6], target: [0, 1.0, 0] },
        },
        visemeMap: { aa: 'aa', ih: 'ih', ou: 'ou', ee: 'ee', oh: 'oh', blinkL: 'blinkLeft', blinkR: 'blinkRight' },
    },
};
export const ACTIVE_AVATAR = 'twin';
