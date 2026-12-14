// The visemeMap uses the VRM 1.0 expression names. three-vrm converts VRM 0.x presets
// (a, i, u, e, o, blink_l, blink_r) to these names when it loads a VRM 0.x file.
export const AVATARS = {
    twin: {
        format: 'vrm',
        url: '/avatars/twin.vrm',
        framing: {
            // Head and shoulders: the hat top to mid-chest fills a 4:5 panel (camera fov 30).
            face: { pos: [0, 1.34, 1.5], target: [0, 1.34, 0] },
            // Wide, short panels (stacked layout on phones and tablets): come closer so the face stays the focus.
            wide: { pos: [0, 1.45, 1.1], target: [0, 1.45, 0] },
            body: { pos: [0, 1.1, 2.6], target: [0, 1.0, 0] },
        },
        visemeMap: { aa: 'aa', ih: 'ih', ou: 'ou', ee: 'ee', oh: 'oh', blinkL: 'blinkLeft', blinkR: 'blinkRight' },
    },
};
export const ACTIVE_AVATAR = 'twin';

/** Camera framing for a canvas of the given aspect ratio (width / height). */
export function pickFraming(config, aspect) {
    const { face, wide } = config.framing;
    return wide && aspect > 1.2 ? wide : face;
}
