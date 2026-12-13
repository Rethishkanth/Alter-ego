import { describe, expect, it } from 'vitest';
import { ACTIVE_AVATAR, AVATARS } from './avatar.config.js';

describe('avatar config', () => {
    it('viseme map covers aa ih ou ee oh blinkL blinkR', () => {
        const map = AVATARS[ACTIVE_AVATAR].visemeMap;
        for (const key of ['aa', 'ih', 'ou', 'ee', 'oh', 'blinkL', 'blinkR']) {
            expect(typeof map[key]).toBe('string');
            expect(map[key].length).toBeGreaterThan(0);
        }
    });
});
