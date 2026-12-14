import { describe, expect, it } from 'vitest';
import { resolveLook } from '../avatar.config.js';
import { buildToonAvatar, countTriangles, headFront, updateMouthGeometry } from './buildToonAvatar.js';
import { MOUTH_SHAPES, blendMouthParams, shapeWeights } from './mouth.js';

describe('buildToonAvatar', () => {
    const avatar = buildToonAvatar(resolveLook({}));

    it('stays within a few thousand triangles', () => {
        const tris = countTriangles(avatar.root);
        expect(tris).toBeGreaterThan(1000);
        expect(tris).toBeLessThan(8000);
    });

    it('has separate, named face parts', () => {
        const names = [];
        avatar.root.traverse((o) => names.push(o.name));
        for (const n of ['head', 'eyeL', 'eyeR', 'browL', 'browR', 'nose', 'hair', 'mouth', 'mouth-teeth', 'mouth-tongue', 'mouth-cavity', 'mouth-upperLip', 'mouth-lowerLip']) {
            expect(names).toContain(n);
        }
        expect(avatar.parts.eyes).toHaveLength(2);
        expect(avatar.lid.shut).toBeGreaterThan(avatar.lid.open);
    });

    it('builds finite mouth geometry for every shape', () => {
        for (const name of MOUTH_SHAPES) {
            updateMouthGeometry(avatar.parts.mouthParts, blendMouthParams(shapeWeights(name)));
            for (const mesh of Object.values(avatar.parts.mouthParts)) {
                const arr = mesh.geometry.attributes.position.array;
                expect(arr.every(Number.isFinite)).toBe(true);
            }
        }
    });

    it('puts the mouth on the front of the face', () => {
        updateMouthGeometry(avatar.parts.mouthParts, blendMouthParams(shapeWeights('ah')));
        const pos = avatar.parts.mouthParts.cavity.geometry.attributes.position;
        for (let i = 0; i < pos.count; i += 1) {
            expect(pos.getZ(i)).toBeGreaterThan(headFront(pos.getX(i), pos.getY(i)));
        }
    });

    it('disposes without throwing', () => {
        expect(() => buildToonAvatar(resolveLook({ skin: 'deep', hair: 'blonde' })).dispose()).not.toThrow();
    });
});
