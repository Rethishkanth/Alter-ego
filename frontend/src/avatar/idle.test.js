import { describe, expect, it } from 'vitest';
import { ARM_REST, idlePose } from './idle.js';

describe('idle pose', () => {
    it('is perfectly still when motion is reduced', () => {
        for (const t of [0, 1.3, 42]) {
            expect(Object.values(idlePose(t, true)).every((v) => v === 0)).toBe(true);
        }
    });

    it('stays within small angles and actually moves over time', () => {
        const seen = new Set();
        for (let t = 0; t < 20; t += 0.1) {
            const p = idlePose(t);
            expect(Math.abs(p.headY)).toBeLessThanOrEqual(0.06);
            expect(Math.abs(p.headX)).toBeLessThanOrEqual(0.02);
            expect(Math.abs(p.headZ)).toBeLessThanOrEqual(0.03);
            expect(Math.abs(p.chestX)).toBeLessThanOrEqual(0.02);
            seen.add(p.headY.toFixed(3));
        }
        expect(seen.size).toBeGreaterThan(10);
    });

    it('lowers the arms by a modest angle', () => {
        expect(ARM_REST).toBeGreaterThan(0.5);
        expect(ARM_REST).toBeLessThan(1.5);
    });
});
