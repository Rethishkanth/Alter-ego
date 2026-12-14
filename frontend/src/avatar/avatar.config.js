// Three avatars are available:
//  - rocketbox: the default, the Microsoft Rocketbox "business male 01" model (MIT) in public/avatars/rocketbox.
//  - toon: a cartoon head built from three.js shapes in code (no file to load). Set ACTIVE_AVATAR = 'toon'.
//  - twin: a VRM file in public/avatars, kept as a fallback. Set ACTIVE_AVATAR = 'twin'.
//
// The visemeMap uses the VRM 1.0 expression names. three-vrm converts VRM 0.x presets
// (a, i, u, e, o, blink_l, blink_r) to these names when it loads a VRM 0.x file.

export const SKIN_TONES = {
    light: '#f6d2b8',
    medium: '#e6b089',
    tan: '#bf8258',
    deep: '#7f4d31',
};

export const HAIR_COLOURS = {
    black: '#24201f',
    darkBrown: '#3f2a1e',
    auburn: '#7b3b1f',
    blonde: '#d0a85e',
};

export const AVATARS = {
    rocketbox: {
        format: 'glb',
        url: '/avatars/rocketbox/male.glb',
        framing: {
            // Head and shoulders in a 4:5 panel (camera fov 30). The model is 1.70 m tall, eyes at 1.59 m.
            // The crop is about 0.44 m wide, so the spread arms fall outside it; the arm bones are lowered too.
            face: { pos: [0, 1.5, 1.08], target: [0, 1.5, 0] },
            // Wide, short panels (stacked layout on phones and tablets).
            wide: { pos: [0, 1.52, 0.86], target: [0, 1.52, 0] },
            body: { pos: [0, 1.2, 2.6], target: [0, 1.0, 0] },
        },
    },
    toon: {
        format: 'procedural',
        url: null,
        look: {
            skin: 'medium',
            hair: 'darkBrown',
            eyes: '#4a2f1f',
            shirt: '#2f6fd6',
        },
        framing: {
            // Head and shoulders in a 4:5 panel (camera fov 30).
            face: { pos: [0, 1.37, 1.06], target: [0, 1.35, 0] },
            // Wide, short panels (stacked layout on phones and tablets): come closer so the face stays the focus.
            wide: { pos: [0, 1.4, 0.86], target: [0, 1.385, 0] },
            body: { pos: [0, 1.2, 2.6], target: [0, 1.1, 0] },
        },
    },
    twin: {
        format: 'vrm',
        url: '/avatars/twin.vrm',
        framing: {
            // Head and shoulders: the hat top to mid-chest fills a 4:5 panel (camera fov 30).
            face: { pos: [0, 1.34, 1.5], target: [0, 1.34, 0] },
            wide: { pos: [0, 1.45, 1.1], target: [0, 1.45, 0] },
            body: { pos: [0, 1.1, 2.6], target: [0, 1.0, 0] },
        },
        visemeMap: { aa: 'aa', ih: 'ih', ou: 'ou', ee: 'ee', oh: 'oh', blinkL: 'blinkLeft', blinkR: 'blinkRight' },
    },
};

export const ACTIVE_AVATAR = 'rocketbox';

/** The avatar config to show. Unknown ids fall back to the cartoon avatar, which needs no file. */
export function resolveAvatar(id = ACTIVE_AVATAR) {
    return AVATARS[id] || AVATARS.toon;
}

/** Colours for the procedural avatar, with preset names resolved to hex values. */
export function resolveLook(look = {}) {
    return {
        skin: SKIN_TONES[look.skin] || look.skin || SKIN_TONES.medium,
        hair: HAIR_COLOURS[look.hair] || look.hair || HAIR_COLOURS.darkBrown,
        eyes: look.eyes || '#4a2f1f',
        shirt: look.shirt || '#2f6fd6',
    };
}

/** Camera framing for a canvas of the given aspect ratio (width / height). */
export function pickFraming(config, aspect) {
    const { face, wide } = config.framing;
    return wide && aspect > 1.2 ? wide : face;
}
