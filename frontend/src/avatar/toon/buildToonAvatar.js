// Builds the cartoon avatar from three.js primitives. No files, textures or downloads.
//
// Everything is modelled in "head units": the head is a deformed sphere of radius about 1,
// centred at the origin of `head`. The whole rig is scaled down to roughly human size at the end.
// Each face part is its own object so it can move on its own: eyes (with gaze, lids, highlights),
// brows and a mouth whose geometry is rebuilt from blended parameters every frame.

import * as THREE from 'three';
import { blendMouthParams, mouthCurves } from './mouth.js';

export const HEAD_SCALE = 0.135; // world metres per head unit
export const HEAD_CENTRE_Y = 1.4; // world height of the head centre

const MOUTH_Y = -0.5;
const MOUTH_COLS = 25;
const EYE_X = 0.38;
const EYE_Y = 0.02;
const EYE_R = 0.23;
const LID_OPEN = -0.5; // radians; upper lid rim a little above the pupil
const LID_SHUT = 0.5; // upper and lower lids meet a little below the middle
const LOWER_OPEN = 0.9;
const LOWER_SHUT = 0.5;
const IRIS_ANGLE = 0.74;

// ---------------------------------------------------------------- head shape

function jaw(y) {
    const t = Math.max(0, -y);
    return 1 - 0.17 * t ** 1.9;
}

function cheek(y) {
    return 1 + 0.045 * Math.exp(-(((y + 0.22) / 0.28) ** 2));
}

function depth(y, front) {
    const t = Math.max(0, -y);
    return (front ? 0.95 : 1.0) * (1 - 0.1 * t * t);
}

const HEAD_Y_SCALE = 1.07;

/** Deform a point of the unit sphere into the head shape. */
export function deformHead(x, y, z) {
    return [x * jaw(y) * cheek(y), y * HEAD_Y_SCALE, z * depth(y, z > 0)];
}

/** Z of the front of the head at head-space (x, y). Returns 0 outside the silhouette. */
export function headFront(x, y) {
    const ys = y / HEAD_Y_SCALE;
    const xs = x / (jaw(ys) * cheek(ys));
    const z0 = Math.sqrt(Math.max(0, 1 - xs * xs - ys * ys));
    return z0 * depth(ys, true);
}

function headNormal(x, y) {
    const e = 0.01;
    const dzdx = (headFront(x + e, y) - headFront(x - e, y)) / (2 * e);
    const dzdy = (headFront(x, y + e) - headFront(x, y - e)) / (2 * e);
    return new THREE.Vector3(-dzdx, -dzdy, 1).normalize();
}

const Z_AXIS = new THREE.Vector3(0, 0, 1);

/** Put `obj` on the face at (x, y), `lift` units off the surface, facing out along the surface normal. */
function placeOnFace(obj, x, y, lift = 0) {
    const n = headNormal(x, y);
    obj.position.set(x, y, headFront(x, y)).addScaledVector(n, lift);
    obj.quaternion.setFromUnitVectors(Z_AXIS, n);
    return obj;
}

// ---------------------------------------------------------------- materials

function colour(hex) {
    return new THREE.Color(hex);
}

function makeMaterials(look) {
    const skin = colour(look.skin);
    const lip = skin.clone().lerp(colour('#c0505a'), 0.42);
    const shade = skin.clone().multiplyScalar(0.86);
    const std = (c, roughness = 0.62, extra = {}) => new THREE.MeshStandardMaterial({ color: c, roughness, metalness: 0, ...extra });
    // A little self-light keeps the shadow side warm and soft, like the toy-like 3D cartoon look.
    const glow = { emissive: skin.clone().multiplyScalar(0.16) };
    return {
        headSkin: std(0xffffff, 0.6, { vertexColors: true, ...glow }),
        skin: std(skin, 0.6, glow),
        skinShade: std(shade, 0.7, glow),
        lid: std(skin, 0.6, glow),
        lip: std(lip, 0.45),
        hair: std(colour(look.hair), 0.58),
        brow: std(colour(look.hair).multiplyScalar(0.85), 0.7),
        sclera: std(colour('#ffffff'), 0.25, { emissive: colour('#ffffff'), emissiveIntensity: 0.5 }),
        iris: std(0xffffff, 0.3, { vertexColors: true }),
        pupil: std(colour('#0c0a0a'), 0.2),
        highlight: new THREE.MeshBasicMaterial({ color: 0xffffff }),
        lash: std(colour('#1a1414'), 0.6),
        cavity: new THREE.MeshBasicMaterial({ vertexColors: true }),
        teeth: new THREE.MeshBasicMaterial({ color: colour('#f7f4ee') }),
        tongue: std(colour('#d8636c'), 0.5),
        shirt: std(colour(look.shirt), 0.8),
        collar: std(colour(look.shirt).multiplyScalar(0.8), 0.8),
    };
}

// ---------------------------------------------------------------- parts

function buildHead(look, mats) {
    const geo = new THREE.SphereGeometry(1, 32, 22);
    const pos = geo.attributes.position;
    const skin = colour(look.skin);
    const blush = skin.clone().lerp(colour('#f06b6b'), 0.55);
    const colours = new Float32Array(pos.count * 3);
    const c = new THREE.Color();
    for (let i = 0; i < pos.count; i += 1) {
        const [x, y, z] = deformHead(pos.getX(i), pos.getY(i), pos.getZ(i));
        pos.setXYZ(i, x, y, z);
        // Soft blush on both cheeks.
        let b = 0;
        if (z > 0) {
            for (const side of [-1, 1]) {
                const dx = x - side * 0.52;
                const dy = y + 0.3;
                b = Math.max(b, Math.exp(-(dx * dx + dy * dy * 1.6) / 0.03));
            }
        }
        c.copy(skin).lerp(blush, 0.55 * b);
        colours[i * 3] = c.r;
        colours[i * 3 + 1] = c.g;
        colours[i * 3 + 2] = c.b;
    }
    geo.setAttribute('color', new THREE.BufferAttribute(colours, 3));
    geo.computeVertexNormals();
    const mesh = new THREE.Mesh(geo, mats.headSkin);
    mesh.name = 'head';
    return mesh;
}

function buildEye(side, look, mats) {
    const socket = new THREE.Group();
    socket.name = side < 0 ? 'eyeL' : 'eyeR';
    const x = side * EYE_X;
    socket.position.set(x, EYE_Y, headFront(x, EYE_Y) - EYE_R * 0.42);
    socket.rotation.y = side * 0.18;
    socket.scale.set(1, 1.15, 0.85);

    const sclera = new THREE.Mesh(new THREE.SphereGeometry(EYE_R, 16, 10), mats.sclera);
    socket.add(sclera);

    // Gaze group: iris and pupil turn together inside the eye.
    const gaze = new THREE.Group();
    const irisGeo = new THREE.SphereGeometry(EYE_R * 1.02, 18, 4, 0, Math.PI * 2, 0, IRIS_ANGLE);
    irisGeo.rotateX(Math.PI / 2);
    const irisCol = colour(look.eyes);
    const ring = irisCol.clone().multiplyScalar(0.45);
    const inner = irisCol.clone().lerp(colour('#c98a4a'), 0.35);
    const ip = irisGeo.attributes.position;
    const ic = new Float32Array(ip.count * 3);
    const c = new THREE.Color();
    for (let i = 0; i < ip.count; i += 1) {
        const r = Math.hypot(ip.getX(i), ip.getY(i)) / (EYE_R * 1.02 * Math.sin(IRIS_ANGLE));
        // light ring around the pupil, dark limbal ring at the edge
        if (r > 0.82) c.copy(irisCol).lerp(ring, (r - 0.82) / 0.18);
        else c.copy(inner).lerp(irisCol, Math.min(1, r / 0.82));
        ic[i * 3] = c.r;
        ic[i * 3 + 1] = c.g;
        ic[i * 3 + 2] = c.b;
    }
    irisGeo.setAttribute('color', new THREE.BufferAttribute(ic, 3));
    gaze.add(new THREE.Mesh(irisGeo, mats.iris));
    const pupilGeo = new THREE.SphereGeometry(EYE_R * 1.03, 14, 2, 0, Math.PI * 2, 0, 0.33);
    pupilGeo.rotateX(Math.PI / 2);
    gaze.add(new THREE.Mesh(pupilGeo, mats.pupil));
    socket.add(gaze);

    // Highlights stay put (they reflect the light, not the gaze).
    const glints = [
        { dir: [0.24, 0.26, 1], r: 0.15 },
        { dir: [-0.2, -0.22, 1], r: 0.065 },
    ];
    for (const g of glints) {
        const disc = new THREE.Mesh(new THREE.CircleGeometry(EYE_R * g.r, 10), mats.highlight);
        const n = new THREE.Vector3(...g.dir).normalize();
        disc.position.copy(n).multiplyScalar(EYE_R * 1.045);
        disc.quaternion.setFromUnitVectors(Z_AXIS, n);
        socket.add(disc);
    }

    // Upper lid: a skin-coloured half shell that rotates down over the eye, with a dark lash line on its rim.
    const lid = new THREE.Group();
    const lidShell = new THREE.Mesh(new THREE.SphereGeometry(EYE_R * 1.08, 20, 5, 0, Math.PI * 2, 0, Math.PI / 2), mats.lid);
    lid.add(lidShell);
    const lashGeo = new THREE.TorusGeometry(EYE_R * 1.08, EYE_R * 0.075, 4, 16, Math.PI);
    lashGeo.rotateX(Math.PI / 2);
    lashGeo.scale(1.04, 1, 1);
    lid.add(new THREE.Mesh(lashGeo, mats.lash));
    lid.rotation.x = LID_OPEN;
    socket.add(lid);

    // Lower lid: a half shell under the eye that rises a little to meet the upper lid in a blink.
    const lower = new THREE.Mesh(new THREE.SphereGeometry(EYE_R * 1.06, 20, 4, 0, Math.PI * 2, Math.PI / 2, Math.PI / 2), mats.lid);
    lower.rotation.x = LOWER_OPEN;
    socket.add(lower);

    return { socket, gaze, lid, lower };
}

function buildBrow(side, mats) {
    const geo = new THREE.CapsuleGeometry(0.042, 0.24, 3, 6);
    geo.rotateZ(Math.PI / 2);
    const p = geo.attributes.position;
    for (let i = 0; i < p.count; i += 1) {
        const x = p.getX(i);
        // thicker toward the nose (inner end), arched, flattened against the skin
        const inner = side * x < 0 ? 1 : 0;
        const along = (side * x + 0.16) / 0.32; // 0 inner .. 1 outer
        const thick = 1.25 - 0.55 * Math.min(1, Math.max(0, along)) + 0.05 * inner;
        p.setY(i, p.getY(i) * thick - 1.6 * x * x + 0.02);
        p.setZ(i, p.getZ(i) * 0.45);
    }
    geo.computeVertexNormals();
    const mesh = new THREE.Mesh(geo, mats.brow);
    const holder = new THREE.Group();
    holder.name = side < 0 ? 'browL' : 'browR';
    const x = side * (EYE_X + 0.02);
    const y = EYE_Y + 0.31;
    placeOnFace(holder, x, y, 0.012);
    holder.add(mesh);
    // Inner ends sit a touch lower than the outer ends: a relaxed, friendly look rather than a worried one.
    const baseTilt = side * 0.08;
    mesh.rotation.z = baseTilt;
    return { holder, mesh, baseY: holder.position.y, baseTilt };
}

function buildNose(mats) {
    const nose = new THREE.Group();
    nose.name = 'nose';
    const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.085, 12, 8), mats.skin);
    bulb.scale.set(1.15, 0.85, 0.9);
    nose.add(bulb);
    for (const side of [-1, 1]) {
        const wing = new THREE.Mesh(new THREE.SphereGeometry(0.05, 8, 5), mats.skin);
        wing.position.set(side * 0.07, -0.02, -0.03);
        nose.add(wing);
    }
    placeOnFace(nose, 0, -0.23, 0.0);
    return nose;
}

function buildEar(side, mats) {
    const ear = new THREE.Group();
    const outer = new THREE.Mesh(new THREE.SphereGeometry(0.2, 10, 8), mats.skin);
    outer.scale.set(0.45, 1, 0.75);
    ear.add(outer);
    const inner = new THREE.Mesh(new THREE.SphereGeometry(0.12, 8, 5), mats.skinShade);
    inner.scale.set(0.35, 0.95, 0.6);
    inner.position.set(side * 0.04, -0.01, 0.03);
    ear.add(inner);
    ear.position.set(side * 0.97, -0.08, -0.05);
    ear.rotation.y = side * 0.35;
    ear.rotation.z = side * -0.08;
    return ear;
}

function ellipsoid(mat, [sx, sy, sz], [x, y, z], [rx = 0, ry = 0, rz = 0] = [], seg = [14, 10]) {
    const m = new THREE.Mesh(new THREE.SphereGeometry(1, seg[0], seg[1]), mat);
    m.scale.set(sx, sy, sz);
    m.position.set(x, y, z);
    m.rotation.set(rx, ry, rz);
    return m;
}

function buildHair(mats) {
    const hair = new THREE.Group();
    hair.name = 'hair';
    // Cap over the skull, tilted so the hairline sits high at the front and low at the back.
    const cap = new THREE.Mesh(new THREE.SphereGeometry(1, 28, 12, 0, Math.PI * 2, 0, 1.52), mats.hair);
    cap.scale.set(1.08, 1.24, 1.08);
    cap.position.set(0, 0.03, -0.03);
    cap.rotation.x = -0.46;
    hair.add(cap);
    // Rounded chunks: volume on top, a side-swept fringe, temples and back.
    const h = mats.hair;
    const seg = [14, 9];
    hair.add(ellipsoid(h, [0.78, 0.27, 0.46], [0.14, 0.76, 0.5], [0.35, 0, -0.22], seg));
    hair.add(ellipsoid(h, [0.5, 0.25, 0.42], [-0.44, 0.72, 0.48], [0.3, 0, 0.42], seg));
    for (const side of [-1, 1]) {
        hair.add(ellipsoid(h, [0.2, 0.42, 0.42], [side * 0.9, 0.3, 0.02], [0.1, 0, side * -0.12], seg));
    }
    hair.add(ellipsoid(h, [0.98, 0.85, 0.55], [0, 0.3, -0.55], [0.15, 0, 0], seg));
    return hair;
}

function buildBody(mats) {
    const body = new THREE.Group();
    body.name = 'body';
    const neck = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.31, 0.5, 14, 1, true), mats.skinShade);
    neck.position.set(0, -0.96, -0.14);
    body.add(neck);
    const profile = [
        [0.0, -1.2], [0.3, -1.21], [0.55, -1.24], [0.8, -1.3], [1.02, -1.38], [1.2, -1.5],
        [1.32, -1.65], [1.4, -1.84], [1.44, -2.1], [1.46, -2.6], [1.46, -3.8],
    ].map(([r, y]) => new THREE.Vector2(r, y));
    const torsoGeo = new THREE.LatheGeometry(profile, 22);
    torsoGeo.scale(1, 1, 0.66);
    const torso = new THREE.Mesh(torsoGeo, mats.shirt);
    torso.position.z = -0.14;
    body.add(torso);
    const collar = new THREE.Mesh(new THREE.TorusGeometry(0.36, 0.05, 5, 20), mats.collar);
    collar.rotation.x = Math.PI / 2;
    collar.position.set(0, -1.2, -0.14);
    body.add(collar);
    return { body, torso, neck };
}

// ---------------------------------------------------------------- mouth

function makeBand(cols, rows, withColour = false) {
    const geo = new THREE.BufferGeometry();
    const count = cols * (rows + 1);
    geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(count * 3), 3));
    if (withColour) geo.setAttribute('color', new THREE.BufferAttribute(new Float32Array(count * 3), 3));
    const index = [];
    for (let j = 0; j < rows; j += 1) {
        for (let i = 0; i < cols - 1; i += 1) {
            const a = j * cols + i;
            const b = a + 1;
            const c = a + cols;
            const d = c + 1;
            index.push(a, c, b, b, c, d);
        }
    }
    geo.setIndex(index);
    geo.userData = { cols, rows };
    return geo;
}

function buildMouth(mats) {
    const mouth = new THREE.Group();
    mouth.name = 'mouth';
    const parts = {
        cavity: new THREE.Mesh(makeBand(MOUTH_COLS, 4, true), mats.cavity),
        tongue: new THREE.Mesh(makeBand(MOUTH_COLS, 2), mats.tongue),
        teeth: new THREE.Mesh(makeBand(MOUTH_COLS, 1), mats.teeth),
        upperLip: new THREE.Mesh(makeBand(MOUTH_COLS, 4), mats.lip),
        lowerLip: new THREE.Mesh(makeBand(MOUTH_COLS, 4), mats.lip),
    };
    for (const [name, mesh] of Object.entries(parts)) {
        mesh.name = `mouth-${name}`;
        mesh.frustumCulled = false; // the geometry changes every frame
        mouth.add(mesh);
    }
    return { mouth, parts };
}

const CAVITY_DEEP = new THREE.Color('#2a0c10');
const CAVITY_LIGHT = new THREE.Color('#6e2630');

/** Rebuild the mouth geometry from blended mouth parameters. */
export function updateMouthGeometry(parts, params) {
    const curves = mouthCurves(params, MOUTH_COLS);
    const { x } = curves;
    const surf = (xi, y) => headFront(xi, MOUTH_Y + y);
    const pucker = (u) => params.pucker * (1 - Math.min(1, u * u));

    const fill = (mesh, bottom, top, lift, bulge = null) => {
        const geo = mesh.geometry;
        const { cols, rows } = geo.userData;
        const pos = geo.attributes.position;
        const col = geo.attributes.color;
        const c = new THREE.Color();
        for (let j = 0; j <= rows; j += 1) {
            const v = j / rows;
            for (let i = 0; i < cols; i += 1) {
                const xi = x[i];
                const y = bottom[i] + (top[i] - bottom[i]) * v;
                const u = xi / curves.extent;
                let z = surf(xi, y) + lift + pucker(u) * 0.6;
                if (bulge) z += bulge(v, u);
                pos.setXYZ(j * cols + i, xi * (1 - params.pucker * 0.3), MOUTH_Y + y, z);
                if (col) {
                    // darker toward the top and the corners: reads as depth
                    const depthShade = Math.min(1, 0.25 + 0.75 * (1 - Math.abs(u)) * (0.4 + 0.6 * (1 - v)));
                    c.copy(CAVITY_DEEP).lerp(CAVITY_LIGHT, depthShade);
                    col.setXYZ(j * cols + i, c.r, c.g, c.b);
                }
            }
        }
        pos.needsUpdate = true;
        if (col) col.needsUpdate = true;
    };

    fill(parts.cavity, curves.lower, curves.upper, 0.012);
    fill(parts.tongue, curves.lower, curves.tongueTop, 0.016, (v) => 0.01 * Math.sin(Math.PI * Math.min(1, v * 1.4)));
    fill(parts.teeth, curves.teethBottom, curves.upper, 0.02 + 0.04 * params.lipTuck);
    const lipBulge = (amount) => (v, u) => amount * Math.sin(Math.PI * (0.15 + 0.85 * v) ** 0.9) * (0.5 + 0.5 * (1 - u * u));
    fill(parts.upperLip, curves.upper, curves.upperOuter, 0.018, lipBulge(0.03 + params.pucker * 0.4));
    const tuck = -0.01 * params.lipTuck;
    fill(parts.lowerLip, curves.lower, curves.lowerOuter, 0.018 + tuck, lipBulge(0.035 + params.pucker * 0.4));
    // The bands run in different directions, so make sure every lit part's normals face the viewer.
    for (const name of ['tongue', 'upperLip', 'lowerLip']) {
        parts[name].geometry.computeVertexNormals();
        flipIfBackFacing(parts[name].geometry);
    }
}

function flipIfBackFacing(geo) {
    const n = geo.attributes.normal;
    let sum = 0;
    for (let i = 0; i < n.count; i += 1) sum += n.getZ(i);
    if (sum >= 0) return;
    for (let i = 0; i < n.count; i += 1) n.setXYZ(i, -n.getX(i), -n.getY(i), -n.getZ(i));
    n.needsUpdate = true;
}

// ---------------------------------------------------------------- assembly

/**
 * Build the avatar.
 * @param {{skin: string, hair: string, eyes: string, shirt: string}} look resolved colours
 */
export function buildToonAvatar(look) {
    const mats = makeMaterials(look);
    // Mouth bands are drawn from both sides: their winding depends on which way they run.
    for (const m of [mats.cavity, mats.teeth, mats.tongue, mats.lip]) m.side = THREE.DoubleSide;

    const root = new THREE.Group();
    root.name = 'toon-avatar';
    const rig = new THREE.Group();
    rig.scale.setScalar(HEAD_SCALE);
    rig.position.y = HEAD_CENTRE_Y;
    root.add(rig);

    const { body, torso, neck } = buildBody(mats);
    rig.add(body);

    // Head pivots at the top of the neck so nods and tilts look natural.
    const headPivot = new THREE.Group();
    headPivot.position.set(0, -0.8, -0.12);
    rig.add(headPivot);
    const head = new THREE.Group();
    head.position.set(0, 0.8, 0.12);
    headPivot.add(head);

    head.add(buildHead(look, mats));
    const eyes = [buildEye(-1, look, mats), buildEye(1, look, mats)];
    for (const e of eyes) head.add(e.socket);
    const brows = [buildBrow(-1, mats), buildBrow(1, mats)];
    for (const b of brows) head.add(b.holder);
    head.add(buildNose(mats));
    head.add(buildEar(-1, mats), buildEar(1, mats));
    head.add(buildHair(mats));
    const { mouth, parts: mouthParts } = buildMouth(mats);
    head.add(mouth);
    updateMouthGeometry(mouthParts, blendMouthParams({}));

    return {
        root,
        parts: { rig, body, torso, neck, headPivot, head, eyes, brows, mouth, mouthParts },
        materials: mats,
        lid: { open: LID_OPEN, shut: LID_SHUT, lowerOpen: LOWER_OPEN, lowerShut: LOWER_SHUT },
        dispose() {
            root.traverse((o) => {
                if (o.geometry) o.geometry.dispose();
            });
            for (const m of Object.values(mats)) m.dispose();
        },
    };
}

/** Number of triangles in an object tree (for the budget test and the report). */
export function countTriangles(object) {
    let total = 0;
    object.traverse((o) => {
        if (!o.isMesh || !o.geometry) return;
        const g = o.geometry;
        total += (g.index ? g.index.count : g.attributes.position.count) / 3;
    });
    return total;
}
