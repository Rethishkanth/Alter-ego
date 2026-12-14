// Bone posing helpers for the Rocketbox rig. They work in world axes (X right, Y up, Z toward the
// viewer), because the 3ds Max Biped bones have their own local axes that are not worth guessing.
import { Euler, Quaternion, Vector3 } from 'three';

const _parentQ = new Quaternion();
const _parentInv = new Quaternion();
const _world = new Quaternion();
const _rot = new Quaternion();
const _euler = new Euler();
const _pos = new Vector3();
const AXIS_Z = new Vector3(0, 0, 1);

/**
 * Rotate `bone` by a rotation expressed in world axes, on top of `base` (its rest quaternion).
 * Safe to call every frame; the result does not accumulate because it always starts from `base`.
 * @param {import('three').Object3D} bone
 * @param {import('three').Quaternion} base  local rest rotation of the bone
 * @param {number} x radians about world X (nod)
 * @param {number} y radians about world Y (turn)
 * @param {number} z radians about world Z (tilt)
 */
export function applyWorldRotation(bone, base, x, y, z) {
    if (!bone.parent) {
        bone.quaternion.copy(base);
        return;
    }
    bone.parent.getWorldQuaternion(_parentQ);
    _parentInv.copy(_parentQ).invert();
    _euler.set(x, y, z, 'YXZ');
    _rot.setFromEuler(_euler);
    // local = parent^-1 * worldRot * parent * base
    _world.copy(_parentInv).multiply(_rot).multiply(_parentQ).multiply(base);
    bone.quaternion.copy(_world);
}

/**
 * Swing the upper arms toward the body, about the world Z axis, once at load time.
 * Left and right are told apart by which side of the body (world X) the bone is on.
 * @param {import('three').Object3D} root
 * @param {number} degrees how far to lower each arm
 * @returns {string[]} names of the bones that were moved
 */
export function lowerArms(root, degrees) {
    root.updateMatrixWorld(true);
    const moved = [];
    const radians = (degrees * Math.PI) / 180;
    const pos = new Quaternion();
    root.traverse((bone) => {
        if (!bone.isBone || !/upperarm/i.test(bone.name) || !bone.parent) return;
        const wx = bone.getWorldPosition(_pos).x;
        if (Math.abs(wx) < 1e-4) return;
        // The model faces +Z, so its left side is +X; a left arm lowers by turning clockwise seen from +Z.
        const angle = wx > 0 ? -radians : radians;
        bone.getWorldQuaternion(_world);
        bone.parent.getWorldQuaternion(_parentQ);
        _rot.setFromAxisAngle(AXIS_Z, angle);
        pos.copy(_parentQ).invert().multiply(_rot).multiply(_world);
        bone.quaternion.copy(pos);
        bone.updateMatrixWorld(true);
        moved.push(bone.name);
    });
    return moved;
}
