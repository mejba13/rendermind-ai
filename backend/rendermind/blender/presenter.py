"""The lesson host: a stylised 3D lecturer built from code, so there is no model file to license.

He faces -Y. One unit is half a head height. `build` returns the root object that places and scales him.
"""

import math
import random

import bpy
import numpy as np
from mathutils import Vector

MOUTH_Z, MOUTH_W = -0.47, 0.27
EYE = (0.315, -0.665, 0.10)

SKIN, HAIR = (0.50, 0.255, 0.150), (0.012, 0.009, 0.008)


def _mat(name, color, rough=0.5, metal=0.0, glow=0.0, coat=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


def _step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def _bump(x, z, cx, cz, sx, sz):
    return np.exp(-(((x - cx) / sx) ** 2) - ((z - cz) / sz) ** 2)


def _grid(points, rows, cols, name, mats, closed=True, face_mat=None):
    """A mesh from a rows x cols array of points. Columns wrap around when closed."""
    wrap = cols if closed else cols - 1
    faces = [
        (r * cols + c, r * cols + (c + 1) % cols, (r + 1) * cols + (c + 1) % cols, (r + 1) * cols + c)
        for r in range(rows - 1)
        for c in range(wrap)
    ]
    me = bpy.data.meshes.new(name)
    me.from_pydata(points.reshape(-1, 3).tolist(), [], faces)
    for m in mats:
        me.materials.append(m)
    if face_mat is not None:
        me.polygons.foreach_set("material_index", face_mat[: rows - 1, :wrap].reshape(-1).astype(np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.update()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _sphere(name, r, loc, mat, scale=(1, 1, 1)):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=48, ring_count=24)
    o = bpy.context.object
    o.name, o.scale = name, scale
    bpy.ops.object.shade_smooth()
    o.data.materials.append(mat)
    return o


def _curve(name, pts, radius, mat, cyclic=False, taper=None):
    d = bpy.data.curves.new(name, "CURVE")
    d.dimensions, d.bevel_depth, d.bevel_resolution, d.use_fill_caps = "3D", radius, 5, True
    s = d.splines.new("NURBS" if not cyclic else "POLY")
    s.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        s.points[i].co = (*p, 1)
        s.points[i].radius = taper[i] if taper else 1
    s.use_cyclic_u = cyclic
    if not cyclic:
        s.use_endpoint_u, s.order_u = True, 3
    d.materials.append(mat)
    o = bpy.data.objects.new(name, d)
    bpy.context.scene.collection.objects.link(o)
    return o


def _sculpt(d, lips=True):
    """Turn unit directions into the head surface."""
    x, y, z = d[..., 0].copy(), d[..., 1].copy(), d[..., 2].copy()
    front = _step(0.05, 0.55, -y)
    low = _step(0.0, 1.0, -z)
    px = 0.76 * x * (1 - 0.19 * low**1.5) * (1 + 0.03 * _step(0.1, 0.7, z))
    py = np.where(y < 0, 0.80, 0.90) * y
    pz = 1.06 * z
    # A squarer jaw, a flatter face and a full back of the skull.
    px = np.sign(px) * np.abs(px) ** 0.93
    py -= 0.10 * _step(0.25, 1.0, -z) * _step(-0.3, 0.6, -y)
    ax = np.abs(px)
    push = np.zeros_like(px)
    push += 0.045 * _bump(ax, pz, 0.42, -0.10, 0.20, 0.17)  # cheekbones
    push += 0.045 * _bump(ax, pz, 0.27, 0.33, 0.24, 0.08)  # brow
    push -= 0.115 * _bump(ax, pz, 0.31, 0.10, 0.19, 0.13)  # eye sockets
    push += 0.085 * _bump(px, pz, 0, -0.86, 0.24, 0.13)  # chin
    push -= 0.030 * _bump(px, pz, 0, -0.69, 0.22, 0.06)
    push += 0.045 * _bump(px, pz, 0, -0.47, 0.30, 0.17)  # muzzle
    # Nose: a ridge that grows towards the tip, then two wings.
    ridge = _step(0.30, -0.16, pz) * _step(-0.29, -0.19, pz)
    push += (0.05 + 0.22 * _step(0.25, -0.17, pz)) * ridge * np.exp(-((px / (0.07 + 0.03 * ridge)) ** 2))
    push += 0.075 * _bump(px, pz, 0, -0.17, 0.105, 0.085)
    push += 0.085 * _bump(ax, pz, 0.115, -0.205, 0.055, 0.055)
    if lips:
        w = np.clip(1 - (ax / (MOUTH_W + 0.02)) ** 2, 0, 1) ** 0.6
        push += 0.040 * w * np.exp(-(((pz - MOUTH_Z - 0.045) / 0.034) ** 2))
        push += 0.054 * w * np.exp(-(((pz - MOUTH_Z + 0.052) / 0.042) ** 2))
        push -= 0.012 * _bump(px, pz, 0, MOUTH_Z + 0.12, 0.03, 0.05)
    py -= push * front
    return np.stack([px, py, pz], -1)


def _directions(rows, cols):
    """Rows bunch up at the mouth line, where the surface must open."""
    mouth = MOUTH_Z / 1.06
    band = np.linspace(mouth + 0.004, mouth - 0.004, 11)
    top = np.sin(np.linspace(math.pi / 2 - 0.02, math.asin(mouth + 0.12), rows))
    near_up = np.linspace(mouth + 0.12, mouth + 0.004, 18)[1:-1]
    near_dn = np.linspace(mouth - 0.004, mouth - 0.16, 22)[1:-1]
    bottom = np.sin(np.linspace(math.asin(mouth - 0.16), -math.pi / 2 + 0.02, rows // 2))
    z = np.concatenate([top, near_up, band, near_dn, bottom])
    # Columns bunch up at the front of the face.
    u = np.linspace(-1, 1, cols, endpoint=False)
    a = math.pi * (0.45 * u + 0.55 * np.sign(u) * np.abs(u) ** 2.0)
    r = np.sqrt(np.clip(1 - z**2, 0, 1))
    d = np.stack([np.outer(r, np.sin(a)), -np.outer(r, np.cos(a)), np.repeat(z[:, None], cols, 1)], -1)
    first = len(top) + len(near_up)
    return d, first, len(band)


def _head(mats):
    d, first, count = _directions(120, 260)
    p = _sculpt(d)
    rows, cols = p.shape[:2]
    ax = np.abs(p[..., 0])
    inside = (ax < MOUTH_W) & (p[..., 1] < 0)
    # The mouth is a hidden pocket along the lip line. Opening the jaw spreads it.
    depth = np.zeros(rows)
    depth[first : first + count] = np.sin(np.linspace(0, math.pi, count)) ** 0.5
    taper = np.clip(1 - (ax / MOUTH_W) ** 2, 0, 1) ** 0.5
    p[..., 1] += depth[:, None] * taper * inside * 0.30

    along = np.zeros(rows)  # 0 on the upper lip, 1 on the lower lip
    along[first : first + count] = np.linspace(0, 1, count)
    along[first + count :] = 1
    zc = p[..., 2]
    face = _step(0.0, 0.5, -p[..., 1])
    curve = np.clip(1 - (ax / (MOUTH_W + 0.03)) ** 2, 0, 1)
    fall = _step(-1.6, MOUTH_Z - 0.10, zc)
    jaw = (
        along[:, None]
        * face
        * np.maximum(curve * fall, 0.55 * _step(0.75, 0.2, ax) * _step(-0.50, -0.72, zc))
    )
    jaw = np.where(along[:, None] > 0, jaw, 0)

    opened = p.copy()
    opened[..., 2] -= 0.20 * jaw
    opened[..., 1] += 0.03 * jaw
    lift = (1 - along[:, None]) * curve * face * np.exp(-(((zc - MOUTH_Z) / 0.10) ** 2))
    opened[..., 2] += 0.03 * lift
    near = face * np.exp(-(((zc - MOUTH_Z) / 0.17) ** 2) - (ax / 0.42) ** 4)
    smile = p.copy()
    smile[..., 0] += 0.075 * np.sign(p[..., 0]) * near * _step(0.05, 0.28, ax)
    smile[..., 2] += 0.095 * near * _step(0.10, 0.30, ax)
    smile[..., 1] += 0.02 * near * _step(0.1, 0.3, ax)
    pucker = p.copy()
    pucker[..., 0] *= 1 - 0.33 * near
    pucker[..., 1] -= 0.055 * near * curve

    r_index = np.arange(rows)[:, None].repeat(cols, 1)
    fm = np.zeros((rows, cols), int)
    lipz = np.where(zc > MOUTH_Z, (zc - MOUTH_Z) / 0.066, (MOUTH_Z - zc) / 0.088)
    fm[(lipz < np.sqrt(np.clip(1 - (ax / (MOUTH_W + 0.01)) ** 2, 0, 1))) & (p[..., 1] < 0)] = 1
    fm[(r_index > first + 1) & (r_index < first + count - 3) & (ax < MOUTH_W * 0.97) & (d[..., 1] < 0)] = 2
    o = _grid(p, rows, cols, "head", mats, face_mat=fm)
    o.shape_key_add(name="Basis")
    for name, shape in (("open", opened), ("smile", smile), ("pucker", pucker)):
        key = o.shape_key_add(name=name)
        key.data.foreach_set("co", shape.reshape(-1))
    return o


def _hair(mat):
    rows, cols = 150, 420
    t = np.linspace(0.015, math.pi * 0.86, rows)
    a = np.linspace(-math.pi, math.pi, cols, endpoint=False)
    d = np.stack(
        [np.outer(np.sin(t), np.sin(a)), -np.outer(np.sin(t), np.cos(a)), np.cos(t)[:, None].repeat(cols, 1)],
        -1,
    )
    p = _sculpt(d, lips=False)
    x, y, z = p[..., 0], p[..., 1], p[..., 2]
    turn = np.abs(np.arctan2(d[..., 0], -d[..., 1]))
    # Height of the hairline around the head: forehead, temple, sideburn, behind the ear, nape.
    line = np.interp(
        turn,
        [0, 0.45, 0.80, 1.02, 1.18, 1.50, 1.62, 1.95, 2.3, 3.15],
        [0.66, 0.67, 0.60, 0.36, -0.06, -0.12, 0.22, 0.10, -0.38, -0.46],
    )
    grow = _step(-0.02, 0.10, z - line)
    # A side parting with volume swept over the top.
    part = x - 0.30
    volume = 0.055 + 0.20 * _step(0.45, 1.0, z) * (0.55 + 0.45 * _step(0.05, -0.25, part))
    volume += 0.13 * _step(0.25, -0.35, part) * _step(0.55, 0.9, z) * _step(0.1, 0.65, -y)
    volume -= 0.05 * np.exp(-((part / 0.035) ** 2)) * _step(0.6, 0.8, z) * _step(-0.5, 0.2, -y)
    sweep = 1.0 * x + 0.55 * np.sin(2.2 * y + 0.6) + 0.35 * z
    flow = np.where(z > 0.55, y * 1.0 + 0.45 * x**2 - 0.25 * x, 0.8 * y + 0.35 * z)
    strands = 0.5 * np.sin(flow * 62 + 3 * np.sin(sweep * 4)) + 0.3 * np.sin(
        flow * 117 + 2 * np.sin(sweep * 7)
    )
    locks = np.sin(flow * 17 + 1.7 * np.sin(sweep * 3))
    volume = volume + 0.007 * strands + 0.016 * locks * _step(0.35, 0.8, z)
    n = d / np.linalg.norm(d, axis=-1, keepdims=True)
    q = p + n * (volume * grow - 0.10 * (1 - grow))[..., None]
    return _grid(q, rows, cols, "hair", [mat])


def _rounded(cx, cz, w, h, y, bend, n=48, power=3.2):
    pts = []
    for i in range(n):
        t = 2 * math.pi * i / n
        c, s = math.cos(t), math.sin(t)
        px = cx + w * math.copysign(abs(c) ** (2 / power), c)
        pz = cz + h * math.copysign(abs(s) ** (2 / power), s)
        pts.append((px, y + bend * px * px, pz))
    return pts


def _face_parts(mats):
    parts, lids = [], []
    for side in (-1, 1):
        ex, ey, ez = side * EYE[0], EYE[1] + 0.135, EYE[2]
        r = 0.158
        parts.append(_sphere("eye", r, (ex, ey, ez), mats["eye"]))
        gaze = Vector((-side * 0.05, -1, -0.02)).normalized()
        for name, size, off, mat in (("iris", 0.079, 0.905, "iris"), ("pupil", 0.040, 0.965, "pupil")):
            o = _sphere(name, size, Vector((ex, ey, ez)) + gaze * r * off, mats[mat], (1, 0.30, 1))
            parts.append(o)
        parts.append(_sphere("glint", 0.0135, (ex - 0.026, ey - r * 1.075, ez + 0.032), mats["glint"]))
        for upper in (True, False):
            t = np.linspace(0, math.pi, 40)
            b = np.linspace(0, math.pi / 2 if upper else math.pi / 2, 18)
            # A quarter shell around the eye that turns on the axis between the corners.
            g = np.stack(
                [
                    np.outer(np.ones(18), np.cos(t)),
                    -np.outer(np.cos(b), np.sin(t)),
                    np.outer(np.sin(b), np.sin(t)),
                ],
                -1,
            )
            rad = r * (1.10 if upper else 1.08)
            lid = _grid(
                g * rad * (1 if upper else np.array([1, 1, -1])), 18, 40, "lid", [mats["skin"]], closed=False
            )
            lid.modifiers.new("thick", "SOLIDIFY").thickness = 0.012
            lid.location = (ex, ey, ez)
            lid.rotation_euler = (-0.42 if upper else 0.50, side * -0.05, 0)
            parts.append(lid)
            if upper:
                lids.append(lid)
        brow = [
            (side * bx, by, bz)
            for bx, by, bz in (
                (0.13, -0.80, 0.365),
                (0.25, -0.81, 0.402),
                (0.39, -0.745, 0.405),
                (0.53, -0.62, 0.335),
            )
        ]
        o = _curve("brow", brow, 0.033, mats["hair"], taper=[0.8, 1.05, 0.9, 0.3])
        parts.append(o)
        ear = _sphere("ear", 0.2, (side * 0.755, 0.06, 0.0), mats["skin"], (0.36, 0.72, 1.12))
        ear.rotation_euler = (0.16, side * 0.12, side * -0.38)
        parts.append(ear)
        rim = [
            (side * (0.80 + 0.012 * math.sin(t)), 0.03 - 0.105 * math.cos(t), 0.015 + 0.185 * math.sin(t))
            for t in np.linspace(-1.2, 3.6, 12)
        ]
        parts.append(_curve("earrim", rim, 0.026, mats["skin"]))
        frame = _rounded(side * 0.325, 0.085, 0.245, 0.195, -0.905, 0.30)
        parts.append(_curve("frame", frame, 0.0165, mats["frame"], cyclic=True))
        parts.append(
            _curve(
                "temple",
                [
                    (side * 0.565, -0.81, 0.13),
                    (side * 0.70, -0.55, 0.13),
                    (side * 0.785, 0.0, 0.12),
                    (side * 0.80, 0.12, 0.03),
                ],
                0.015,
                mats["frame"],
            )
        )
    parts.append(
        _curve(
            "bridge",
            [(-0.085, -0.905, 0.115), (0, -0.935, 0.15), (0.085, -0.905, 0.115)],
            0.0155,
            mats["frame"],
        )
    )
    # Upper teeth sit behind the lip and show only when the mouth opens.
    t = np.linspace(-1, 1, 40)
    arc = np.stack([0.225 * t, -0.785 + 0.20 * t**2, np.zeros(40)], -1)
    teeth = np.stack([arc + np.array([0, 0.012 * k, MOUTH_Z + 0.055 - 0.034 * k]) for k in range(4)])
    parts.append(_grid(teeth, 4, 40, "teeth", [mats["teeth"]], closed=False))
    parts.append(_sphere("tongue", 0.13, (0, -0.60, MOUTH_Z - 0.17), mats["lip"], (1.1, 1, 0.42)))
    return parts, lids


def _loft(rings, name, mat, cols=96, power=2.5):
    """Rings of (z, centre_y, half width, half depth) become a smooth body."""
    zs = [r[0] for r in rings]
    zz = np.linspace(zs[0], zs[-1], 70)
    order = np.argsort(zs)
    cy, w, dp = (
        np.interp(zz, np.array(zs)[order], np.array([r[i] for r in rings])[order]) for i in (1, 2, 3)
    )
    for _ in range(3):
        for v in (cy, w, dp):
            v[1:-1] = (v[:-2] + 2 * v[1:-1] + v[2:]) / 4
    a = np.linspace(0, 2 * math.pi, cols, endpoint=False)
    c, s = np.cos(a), np.sin(a)
    x = np.sign(c) * np.abs(c) ** (2 / power)
    y = np.sign(s) * np.abs(s) ** (2 / power)
    p = np.stack([np.outer(w, x), cy[:, None] + np.outer(dp, y), zz[:, None].repeat(cols, 1)], -1)
    return _grid(p, 70, cols, name, [mat])


def _torso_front(x, z):
    """Depth of the jacket front, used to lay the shirt and lapels on it."""
    return -0.60 - 0.10 * _step(-1.6, -2.7, z) + 0.16 * (abs(x) / 1.2) ** 2 + 0.28 * _step(-2.05, -1.45, z)


def _panel(outline, name, mat, lift, thick=0.03):
    """A cloth panel between two edges, each a list of (x, z), laid on the chest."""
    left, right = outline
    n, m = 40, 12
    ts = np.linspace(0, 1, n)

    def edge(e):
        k = np.linspace(0, 1, len(e))
        return np.stack([np.interp(ts, k, [q[i] for q in e]) for i in (0, 1)], -1)

    a, b = edge(left), edge(right)
    pts = np.zeros((n, m, 3))
    for j, u in enumerate(np.linspace(0, 1, m)):
        q = a * (1 - u) + b * u
        pts[:, j, 0], pts[:, j, 2] = q[:, 0], q[:, 1]
        pts[:, j, 1] = [_torso_front(xx, zz) - lift for xx, zz in q]
    o = _grid(pts, n, m, name, [mat], closed=False)
    s = o.modifiers.new("thick", "SOLIDIFY")
    s.thickness, s.offset = thick, 0
    b = o.modifiers.new("soft", "BEVEL")
    b.width, b.segments = 0.012, 3
    return o


def _hand(mat, cuff):
    """An open hand, palm up, that points along +X. Fingers and palm melt into one surface."""
    bones = [([(0, 0, 0), (0.18, 0, 0.0), (0.42, 0, 0.01)], 0.17, [0.72, 1.0, 0.95])]
    for k, (y, length) in enumerate(((-0.150, 0.36), (-0.052, 0.42), (0.048, 0.39), (0.140, 0.30))):
        lift = 0.03 * k
        bones.append(
            (
                [
                    (0.36, y * 0.8, 0.0),
                    (0.52, y * 1.05, 0.015),
                    (0.52 + length * 0.55, y * 1.2, 0.05 + lift),
                    (0.52 + length, y * 1.25, 0.13 + lift),
                ],
                0.062,
                [1.1, 1.05, 0.95, 0.75],
            )
        )
    bones.append(
        (
            [(0.12, -0.12, 0.02), (0.26, -0.27, 0.07), (0.42, -0.36, 0.15), (0.50, -0.38, 0.22)],
            0.070,
            [1.1, 1.1, 0.95, 0.75],
        )
    )
    bpy.ops.object.select_all(action="DESELECT")
    objs = [_curve("bone", pts, rad, mat, taper=tp) for pts, rad, tp in bones]
    palm = _sphere("palm", 0.21, (0.28, 0, 0.0), mat, (1.12, 0.95, 0.46))
    for o in [*objs, palm]:
        o.select_set(True)
    bpy.context.view_layer.objects.active = palm
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.join()
    hand = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    melt = hand.modifiers.new("melt", "REMESH")
    melt.mode, melt.voxel_size, melt.use_smooth_shade = "VOXEL", 0.014, True
    soft = hand.modifiers.new("soft", "SMOOTH")
    soft.factor, soft.iterations = 0.6, 9
    band = _curve("cuff", [(-0.16, 0, 0), (0.02, 0, 0)], 0.185, cuff)
    return [hand, band]


def _body(mats):
    parts = [
        _loft(
            [
                (-0.55, 0.12, 0.36, 0.38),
                (-1.0, 0.14, 0.36, 0.39),
                (-1.45, 0.14, 0.42, 0.43),
                (-1.9, 0.10, 0.55, 0.45),
            ],
            "neck",
            mats["skin"],
            power=2.05,
        ),
        _loft(
            [
                (-1.36, 0.20, 0.42, 0.34),
                (-1.47, 0.19, 0.72, 0.44),
                (-1.60, 0.17, 1.10, 0.52),
                (-1.82, 0.14, 1.42, 0.60),
                (-2.3, 0.08, 1.46, 0.70),
                (-3.0, 0.04, 1.30, 0.75),
                (-4.0, 0.04, 1.20, 0.75),
                (-6.0, 0.04, 1.20, 0.74),
            ],
            "jacket",
            mats["jacket"],
            power=2.3,
        ),
        _panel(
            (
                [(-0.36, -1.36), (-0.34, -1.9), (-0.20, -2.7), (0.0, -3.75)],
                [(0.36, -1.36), (0.34, -1.9), (0.20, -2.7), (0.02, -3.75)],
            ),
            "shirt",
            mats["shirt"],
            0.075,
        ),
        _curve("tie", [(0, -0.52, -1.58), (0, -0.70, -1.78)], 0.085, mats["tie"], taper=[1.0, 0.75]),
        _panel(
            ([(-0.055, -1.76), (-0.10, -2.4), (-0.13, -3.70)], [(0.055, -1.76), (0.10, -2.4), (0.13, -3.70)]),
            "tie",
            mats["tie"],
            0.105,
            0.03,
        ),
        _curve(
            "arm",
            [
                (-0.95, 0.12, -1.98),
                (-1.32, 0.12, -2.02),
                (-1.58, 0.10, -2.7),
                (-1.64, 0.02, -3.8),
                (-1.55, -0.3, -5.6),
            ],
            0.42,
            mats["jacket"],
            taper=[0.7, 1.0, 1.0, 0.86, 0.8],
        ),
        _curve(
            "arm",
            [
                (0.95, 0.12, -1.98),
                (1.32, 0.12, -2.02),
                (1.60, 0.10, -2.7),
                (1.68, 0.04, -3.35),
                (1.66, -0.12, -3.72),
            ],
            0.42,
            mats["jacket"],
            taper=[0.7, 1.0, 1.0, 0.88, 0.84],
        ),
    ]
    for s in (-1, 1):
        inner = [(s * 0.40, -1.34), (s * 0.40, -1.75), (s * 0.27, -2.5), (s * 0.01, -3.72)]
        outer = [(s * 0.62, -1.40), (s * 0.78, -2.0), (s * 0.60, -2.62), (s * 0.05, -3.78)]
        parts.append(_panel((inner, outer), "lapel", mats["lapel"], 0.115, 0.045))
        parts.append(
            _panel(
                (
                    [(s * 0.03, -1.52), (s * 0.13, -1.66), (s * 0.24, -1.93)],
                    [(s * 0.42, -1.18), (s * 0.47, -1.40), (s * 0.36, -1.86)],
                ),
                "collar",
                mats["shirt"],
                0.15,
                0.04,
            )
        )
    # The forearm turns at the elbow, so the open hand can move while he talks.
    elbow = bpy.data.objects.new("elbow", None)
    bpy.context.scene.collection.objects.link(elbow)
    elbow.location = (1.64, -0.10, -3.72)
    fore = _curve(
        "forearm",
        [(0, 0, 0), (0.0, -0.40, 0.16), (0.02, -0.95, 0.42), (0.04, -1.32, 0.60)],
        0.36,
        mats["jacket"],
        taper=[1.0, 0.98, 0.78, 0.66],
    )
    wrist = bpy.data.objects.new("wrist", None)
    bpy.context.scene.collection.objects.link(wrist)
    wrist.location, wrist.rotation_euler = (0.05, -1.38, 0.63), (0.35, -0.30, -0.75)
    for o in _hand(mats["skin"], mats["shirt"]):
        o.parent = wrist
    fore.parent = wrist.parent = elbow
    return [*parts, elbow], elbow, wrist


def build(seed, frames, fps, mouth):
    """Create the host and his motion. `mouth` is a list of [seconds, open, wide, round] from the voice."""
    mats = {
        "skin": _mat("skin", SKIN, 0.52),
        "lip": _mat("lip", (0.33, 0.105, 0.075), 0.42),
        "dark": _mat("mouth", (0.02, 0.004, 0.004), 0.9),
        "teeth": _mat("teeth", (0.82, 0.80, 0.74), 0.3, glow=0.05),
        "eye": _mat("eyewhite", (0.80, 0.80, 0.80), 0.25, coat=0.6),
        "iris": _mat("iris", (0.055, 0.022, 0.010), 0.25, coat=1.0),
        "pupil": _mat("pupil", (0.002, 0.002, 0.002), 0.15, coat=1.0),
        "glint": _mat("glint", (1, 1, 1), 0.2, glow=2.0),
        "hair": _mat("hair", HAIR, 0.42),
        "frame": _mat("frame", (0.008, 0.008, 0.012), 0.22, coat=0.8),
        "jacket": _mat("jacket", (0.018, 0.030, 0.085), 0.72),
        "lapel": _mat("lapel", (0.013, 0.021, 0.062), 0.6),
        "shirt": _mat("shirt", (0.74, 0.78, 0.86), 0.7),
        "tie": _mat("tie", (0.16, 0.05, 0.62), 0.45),
    }
    scene = bpy.context.scene
    root, neck = (bpy.data.objects.new(n, None) for n in ("host", "host-head"))
    for o in (root, neck):
        scene.collection.objects.link(o)
    neck.parent, neck.location = root, (0, 0.15, -0.85)
    head = _head([mats["skin"], mats["lip"], mats["dark"]])
    parts, lids = _face_parts(mats)
    for o in [head, _hair(mats["hair"]), *parts]:
        o.parent = neck
        o.matrix_parent_inverse = neck.matrix_basis.inverted()
    body, elbow, wrist = _body(mats)
    for o in body:
        o.parent = root
    _freeze([o for o in root.children_recursive if o.type in {"MESH", "CURVE"} and o is not head])
    keys = head.data.shape_keys.key_blocks
    _speak(keys, mouth)
    _live(random.Random(seed), root, neck, lids, elbow, wrist, frames, fps, mouth)  # noqa: S311
    return root


def _freeze(objs):
    """Bake modifiers and curves into plain meshes, so Blender does not rebuild them on every frame."""
    graph = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.type == "MESH" and not o.modifiers:
            continue
        baked = bpy.data.meshes.new_from_object(o.evaluated_get(graph))
        if o.type == "MESH":
            o.modifiers.clear()
            o.data = baked
            continue
        solid = bpy.data.objects.new(o.name, baked)
        bpy.context.scene.collection.objects.link(solid)
        solid.parent, solid.matrix_parent_inverse = o.parent, o.matrix_parent_inverse.copy()
        solid.matrix_basis = o.matrix_basis.copy()
        baked.polygons.foreach_set("use_smooth", np.ones(len(baked.polygons), dtype=bool))
        bpy.data.objects.remove(o)


def _speak(keys, mouth):
    fps = bpy.context.scene.render.fps
    for t, wide_open, wide, round_ in mouth or [[0, 0, 0.6, 0]]:
        for name, value in (("open", wide_open), ("smile", 0.30 + 0.45 * wide), ("pucker", round_)):
            keys[name].value = value
            keys[name].keyframe_insert("value", frame=t * fps + 1)


def _live(rng, root, neck, lids, elbow, wrist, frames, fps, mouth):
    """Blinks, breathing and small head turns, so he never looks frozen."""
    total = frames / fps
    t, rest = rng.uniform(0.8, 2.2), lids[0].rotation_euler.x
    while t < total:
        for dt, x in ((0, rest), (0.07, rest + 1.02), (0.11, rest + 1.02), (0.22, rest)):
            for lid in lids:
                lid.rotation_euler.x = x
                lid.keyframe_insert("rotation_euler", index=0, frame=(t + dt) * fps + 1)
        t += rng.uniform(2.2, 4.8)
    t, home = 0.0, neck.location.copy()
    glance = False
    while t < total + 1.5:
        # He speaks to the viewer and looks at the board now and then.
        turn = rng.uniform(0.20, 0.34) if glance else rng.uniform(-0.05, 0.10)
        neck.rotation_euler = (rng.uniform(-0.05, 0.06), rng.uniform(-0.035, 0.035), turn)
        neck.location = home + Vector((0, 0, rng.uniform(-0.012, 0.012)))
        neck.keyframe_insert("rotation_euler", frame=t * fps + 1)
        neck.keyframe_insert("location", frame=t * fps + 1)
        root.rotation_euler = (0, rng.uniform(-0.012, 0.012), 0.10 + turn * 0.18)
        root.keyframe_insert("rotation_euler", frame=t * fps + 1)
        # The hand rises with each new thought and rests in between.
        elbow.rotation_euler = (rng.uniform(-0.45, -0.02), rng.uniform(-0.05, 0.05), rng.uniform(-0.10, 0.45))
        elbow.keyframe_insert("rotation_euler", frame=t * fps + 1)
        wrist.rotation_euler = (
            0.35 + rng.uniform(-0.2, 0.2),
            -0.30 + rng.uniform(-0.2, 0.15),
            -0.75 + rng.uniform(-0.1, 0.3),
        )
        wrist.keyframe_insert("rotation_euler", frame=t * fps + 1)
        t += rng.uniform(0.7, 1.3)
        glance = not glance and rng.random() < 0.3
