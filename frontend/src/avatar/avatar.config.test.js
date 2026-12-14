import { describe, expect, it } from 'vitest';
import { ACTIVE_AVATAR, AVATARS, HAIR_COLOURS, SKIN_TONES, pickFraming, resolveAvatar, resolveLook } from './avatar.config.js';

describe('avatar switch', () => {
    it('defaults to the Rocketbox male avatar', () => {
        expect(ACTIVE_AVATAR).toBe('rocketbox');
        expect(resolveAvatar().format).toBe('glb');
        expect(resolveAvatar().url).toBe('/avatars/rocketbox/male.glb');
    });

    it('keeps the cartoon avatar available as a fallback', () => {
        expect(resolveAvatar('toon').format).toBe('procedural');
        expect(resolveAvatar('toon').url).toBeNull();
    });

    it('keeps the VRM avatar available as a fallback', () => {
        expect(resolveAvatar('twin').format).toBe('vrm');
        expect(resolveAvatar('twin').url).toMatch(/\.vrm$/);
    });

    it('falls back to the cartoon avatar for unknown ids', () => {
        expect(resolveAvatar('nope')).toBe(AVATARS.toon);
    });
});

describe('look presets', () => {
    it('resolves preset names to colours', () => {
        const look = resolveLook({ skin: 'deep', hair: 'blonde' });
        expect(look.skin).toBe(SKIN_TONES.deep);
        expect(look.hair).toBe(HAIR_COLOURS.blonde);
    });

    it('accepts raw colours and fills in defaults', () => {
        expect(resolveLook({ skin: '#123456' }).skin).toBe('#123456');
        const look = resolveLook();
        expect(look.skin).toBe(SKIN_TONES.medium);
        expect(look.hair).toBe(HAIR_COLOURS.darkBrown);
        for (const v of Object.values(look)) expect(v).toMatch(/^#[0-9a-f]{6}$/i);
    });

    it('offers several skin tones and hair colours', () => {
        expect(Object.keys(SKIN_TONES).length).toBeGreaterThanOrEqual(4);
        expect(Object.keys(HAIR_COLOURS).length).toBeGreaterThanOrEqual(4);
    });
});

describe('VRM fallback config', () => {
    it('viseme map covers aa ih ou ee oh blinkL blinkR', () => {
        const map = AVATARS.twin.visemeMap;
        for (const key of ['aa', 'ih', 'ou', 'ee', 'oh', 'blinkL', 'blinkR']) {
            expect(typeof map[key]).toBe('string');
            expect(map[key].length).toBeGreaterThan(0);
        }
    });
});

describe('framing', () => {
    for (const id of Object.keys(AVATARS)) {
        const config = AVATARS[id];

        it(`${id}: uses the head-and-shoulders framing for tall and square panels`, () => {
            expect(pickFraming(config, 0.8)).toBe(config.framing.face);
            expect(pickFraming(config, 1)).toBe(config.framing.face);
        });

        it(`${id}: moves closer for wide, short panels`, () => {
            expect(pickFraming(config, 2)).toBe(config.framing.wide);
            expect(config.framing.wide.pos[2]).toBeLessThan(config.framing.face.pos[2]);
        });

        it(`${id}: always looks at the head height, never at the feet`, () => {
            for (const f of [config.framing.face, config.framing.wide]) {
                expect(f.target[1]).toBeGreaterThan(1.2);
                expect(f.target[1]).toBeLessThan(1.6);
            }
        });
    }
});
