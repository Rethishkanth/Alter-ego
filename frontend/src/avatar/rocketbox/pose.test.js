import { describe, expect, it } from 'vitest';
import { Bone, Quaternion, Vector3 } from 'three';
import { applyWorldRotation, lowerArms } from './pose.js';

/** hips -> spine -> two upper arms, each with a hand that points along the arm. Arms hang out and down at 45 degrees. */
function rig() {
    const root = new Bone();
    root.name = 'Bip01_Pelvis';
    const spine = new Bone();
    spine.position.set(0, 1.2, 0);
    root.add(spine);
    const make = (name, side) => {
        const arm = new Bone();
        arm.name = name;
        arm.position.set(0.2 * side, 0.1, 0);
        // rotate the local frame so local +Y points down and outward
        arm.quaternion.setFromAxisAngle(new Vector3(0, 0, 1), side * (Math.PI / 4) + Math.PI);
        const hand = new Bone();
        hand.name = name.replace('UpperArm', 'Hand');
        hand.position.set(0, 0.3, 0);
        arm.add(hand);
        spine.add(arm);
        return { arm, hand };
    };
    const left = make('Bip01_L_UpperArm', 1);
    const right = make('Bip01_R_UpperArm', -1);
    root.updateMatrixWorld(true);
    return { root, spine, left, right };
}

const handOffset = (side) => {
    const p = new Vector3();
    side.hand.getWorldPosition(p);
    const a = new Vector3();
    side.arm.getWorldPosition(a);
    return p.sub(a);
};

describe('lowerArms', () => {
    it('moves only the upper arm bones', () => {
        const { root } = rig();
        expect(lowerArms(root, 40).sort()).toEqual(['Bip01_L_UpperArm', 'Bip01_R_UpperArm']);
    });

    it('swings both arms toward the body by the requested angle', () => {
        const { root, left, right } = rig();
        const beforeL = handOffset(left);
        const beforeR = handOffset(right);
        lowerArms(root, 30);
        root.updateMatrixWorld(true);
        const afterL = handOffset(left);
        const afterR = handOffset(right);
        // Hand is closer to the body's centre line than before, on each side.
        expect(Math.abs(afterL.x)).toBeLessThan(Math.abs(beforeL.x));
        expect(Math.abs(afterR.x)).toBeLessThan(Math.abs(beforeR.x));
        expect(beforeL.angleTo(afterL)).toBeCloseTo((30 * Math.PI) / 180, 4);
        expect(beforeR.angleTo(afterR)).toBeCloseTo((30 * Math.PI) / 180, 4);
        // Mirrored, not both on one side.
        expect(Math.sign(afterL.x)).not.toBe(Math.sign(afterR.x));
    });
});

describe('applyWorldRotation', () => {
    it('turns about the world Y axis regardless of the bone frame and does not accumulate', () => {
        const { root, left } = rig();
        const bone = left.arm;
        const base = bone.quaternion.clone();
        const before = new Quaternion();
        bone.getWorldQuaternion(before);
        for (let i = 0; i < 5; i += 1) {
            applyWorldRotation(bone, base, 0, 0.3, 0);
            root.updateMatrixWorld(true);
        }
        const after = new Quaternion();
        bone.getWorldQuaternion(after);
        expect(before.angleTo(after)).toBeCloseTo(0.3, 5);
        // The relative rotation, in world axes, is a pure Y turn.
        const delta = after.clone().multiply(before.clone().invert());
        expect(Math.abs(delta.y)).toBeCloseTo(Math.sin(0.15), 5);
        expect(Math.abs(delta.x) + Math.abs(delta.z)).toBeLessThan(1e-6);
    });

    it('returns to the rest pose with zero angles', () => {
        const { left } = rig();
        const base = left.arm.quaternion.clone();
        applyWorldRotation(left.arm, base, 0.2, 0.2, 0.2);
        applyWorldRotation(left.arm, base, 0, 0, 0);
        expect(left.arm.quaternion.angleTo(base)).toBeLessThan(1e-6);
    });
});
