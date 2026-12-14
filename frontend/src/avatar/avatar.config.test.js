import { describe, expect, it } from 'vitest';
import { ACTIVE_AVATAR, AVATARS, pickFraming } from './avatar.config.js';

describe('avatar config', () => {
    it('viseme map covers aa ih ou ee oh blinkL blinkR', () => {
        const map = AVATARS[ACTIVE_AVATAR].visemeMap;
        for (const key of ['aa', 'ih', 'ou', 'ee', 'oh', 'blinkL', 'blinkR']) {
            expect(typeof map[key]).toBe('string');
            expect(map[key].length).toBeGreaterThan(0);
        }
    });
});

describe('framing', () => {
    const config = AVATARS[ACTIVE_AVATAR];

    it('uses the head-and-shoulders framing for tall and square panels', () => {
        expect(pickFraming(config, 0.8)).toBe(config.framing.face);
        expect(pickFraming(config, 1)).toBe(config.framing.face);
    });

    it('moves closer for wide, short panels', () => {
        expect(pickFraming(config, 2)).toBe(config.framing.wide);
        expect(config.framing.wide.pos[2]).toBeLessThan(config.framing.face.pos[2]);
    });

    it('always looks at the head height, never at the feet', () => {
        for (const f of [config.framing.face, config.framing.wide]) {
            expect(f.target[1]).toBeGreaterThan(1.2);
            expect(f.target[1]).toBeLessThan(1.6);
        }
    });
});
