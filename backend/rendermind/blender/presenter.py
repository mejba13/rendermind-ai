"""The lesson host: a stylised 3D lecturer built from code, so there is no model file to license.

He faces -Y. One unit is half a head height. `build` returns the root object that places and scales him.
"""

import math
import random

import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

MOUTH_Z, MOUTH_W = -0.47, 0.27
EYE = (0.304, -0.668, 0.10)

HAIRS = 20000
SKIN, HAIR = (0.55, 0.235, 0.135), (0.010, 0.0075, 0.006)
IRIS_R = 0.091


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


def _nodes(m):
    t = m.node_tree
    return t, t.nodes["Principled BSDF"]


def _skin(name, tone=False, lip=False):
    """Skin with pores, uneven colour and light that scatters below the surface."""
    m = _mat(name, SKIN, 0.47)
    t, b = _nodes(m)
    n, link = t.nodes, t.links.new
    if tone:
        place = n.new("ShaderNodeAttribute")
        place.attribute_name = "rest"
        where = place.outputs["Vector"]
    else:
        where = n.new("ShaderNodeTexCoord").outputs["Object"]
    blotch, pore, fine = (n.new("ShaderNodeTexNoise") for _ in range(3))
    for node, scale, detail in ((blotch, 5.5, 4), (pore, 62, 3), (fine, 165, 2)):
        node.inputs["Scale"].default_value, node.inputs["Detail"].default_value = scale, detail
        link(where, node.inputs["Vector"])
    mix = n.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "OVERLAY"
    mix.inputs["Factor"].default_value = 0.22
    if tone:
        colour = n.new("ShaderNodeAttribute")
        colour.attribute_name = "tone"
        link(colour.outputs["Color"], mix.inputs["A"])
    else:
        mix.inputs["A"].default_value = (*SKIN, 1)
    link(blotch.outputs["Color"], mix.inputs["B"])
    link(mix.outputs["Result"], b.inputs["Base Color"])
    bump1, bump2 = n.new("ShaderNodeBump"), n.new("ShaderNodeBump")
    bump1.inputs["Strength"].default_value, bump1.inputs["Distance"].default_value = 0.08, 0.01
    bump2.inputs["Strength"].default_value, bump2.inputs["Distance"].default_value = 0.04, 0.004
    link(pore.outputs["Fac"], bump1.inputs["Height"])
    link(fine.outputs["Fac"], bump2.inputs["Height"])
    link(bump1.outputs["Normal"], bump2.inputs["Normal"])
    link(bump2.outputs["Normal"], b.inputs["Normal"])
    rough = n.new("ShaderNodeMapRange")
    rough.inputs["To Min"].default_value, rough.inputs["To Max"].default_value = (
        (0.24, 0.42) if lip else (0.38, 0.60)
    )
    link(pore.outputs["Fac"], rough.inputs["Value"])
    link(rough.outputs["Result"], b.inputs["Roughness"])
    b.inputs["Subsurface Weight"].default_value = 0.16
    b.inputs["Subsurface Radius"].default_value = (0.10, 0.035, 0.018)
    b.inputs["Subsurface Scale"].default_value = 0.5
    return m


def _iris():
    m = _mat("iris", (0.1, 0.04, 0.01), 0.32, coat=0.05)
    t, b = _nodes(m)
    n, link = t.nodes, t.links.new
    place, flat, size, ramp = (
        n.new("ShaderNodeTexCoord"),
        n.new("ShaderNodeVectorMath"),
        n.new("ShaderNodeVectorMath"),
        n.new("ShaderNodeValToRGB"),
    )
    b.inputs["Specular IOR Level"].default_value = 0.12
    flat.operation, flat.inputs[1].default_value = "MULTIPLY", (1 / IRIS_R, 0, 1 / IRIS_R)
    size.operation = "LENGTH"
    link(place.outputs["Object"], flat.inputs[0])
    link(flat.outputs[0], size.inputs[0])
    link(size.outputs["Value"], ramp.inputs["Fac"])
    stops = (
        (0.0, (0, 0, 0)),
        (0.40, (0.001, 0.001, 0.001)),
        (0.46, (0.09, 0.032, 0.012)),
        (0.72, (0.045, 0.014, 0.007)),
        (0.93, (0.012, 0.005, 0.003)),
        (1.0, (0.50, 0.46, 0.43)),
    )
    ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
    for i, (at, c) in enumerate(stops):
        e = ramp.color_ramp.elements[0] if i == 0 else ramp.color_ramp.elements.new(at)
        e.position, e.color = at, (*c, 1)
    link(ramp.outputs["Color"], b.inputs["Base Color"])
    return m


def _cloth(name, color):
    m = _mat(name, color, 0.92)
    t, b = _nodes(m)
    n, link = t.nodes, t.links.new
    where = n.new("ShaderNodeTexCoord")
    knit, bump = n.new("ShaderNodeTexNoise"), n.new("ShaderNodeBump")
    knit.inputs["Scale"].default_value, knit.inputs["Detail"].default_value = 95, 3
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = 0.22, 0.008
    link(where.outputs["Object"], knit.inputs["Vector"])
    link(knit.outputs["Fac"], bump.inputs["Height"])
    link(bump.outputs["Normal"], b.inputs["Normal"])
    b.inputs["Sheen Weight"].default_value = 0.25
    b.inputs["Specular IOR Level"].default_value = 0.25
    return m


def _hairs(name, points, radius, mat):
    """Real strands. `points` is strands x steps x 3 and `radius` is per step."""
    count, steps = points.shape[:2]
    data = bpy.data.hair_curves.new(name)
    data.add_curves([steps] * count)
    data.points.foreach_set("position", points.reshape(-1).astype(np.float32))
    data.points.foreach_set("radius", np.tile(radius, count).astype(np.float32))
    data.materials.append(mat)
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    return o


def _tree(o):
    me = o.data
    return BVHTree.FromPolygons([v.co for v in me.vertices], [p.vertices for p in me.polygons])


def _comb(tree, roots, ways, lengths, lifts, steps):
    """Grow strands that follow a surface, like combed hair."""
    out = np.zeros((len(roots), steps, 3))
    for i, (root, way, length, lift) in enumerate(zip(roots, ways, lengths, lifts, strict=True)):
        at, way = Vector(root), Vector(way)
        out[i, 0] = root
        for k in range(1, steps):
            f = k / (steps - 1)
            near, normal, _, _ = tree.find_nearest(at + way * (length / (steps - 1)))
            if normal.dot(near) < 0:
                normal = -normal
            at = near
            out[i, k] = near + normal * lift * math.sin(min(1, f * 1.4) * math.pi / 2)
            way = (way - normal * way.dot(normal)).normalized()
    return out


def _melt(objs, voxel, rounds):
    """Join parts into one smooth surface."""
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.convert(target="MESH")
    bpy.context.view_layer.objects.active = bpy.context.selected_objects[0]
    bpy.ops.object.join()
    o = bpy.context.object
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    melt = o.modifiers.new("melt", "REMESH")
    melt.mode, melt.voxel_size, melt.use_smooth_shade = "VOXEL", voxel, True
    soft = o.modifiers.new("soft", "SMOOTH")
    soft.factor, soft.iterations = 0.6, rounds
    baked = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    o.modifiers.clear()
    o.data = baked
    return o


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
    px = 0.76 * x * (1 - 0.20 * low**1.5) * (1 + 0.03 * _step(0.1, 0.7, z))
    py = np.where(y < 0, 0.80, 0.90) * y
    pz = 1.06 * z
    # A squarer jaw, a flatter face and a full back of the skull.
    px = np.sign(px) * np.abs(px) ** 0.91
    py -= 0.10 * _step(0.25, 1.0, -z) * _step(-0.3, 0.6, -y)
    ax = np.abs(px)
    push = np.zeros_like(px)
    push += 0.045 * _bump(ax, pz, 0.42, -0.10, 0.20, 0.17)  # cheekbones
    push += 0.026 * _bump(ax, pz, 0.27, 0.33, 0.24, 0.08)  # brow
    push -= 0.125 * _bump(ax, pz, 0.31, 0.10, 0.22, 0.16)  # eye sockets
    push += 0.065 * _bump(px, pz, 0, -0.85, 0.33, 0.16)  # chin
    push -= 0.012 * _bump(px, pz, 0, -0.69, 0.22, 0.06)
    push += 0.045 * _bump(px, pz, 0, -0.47, 0.30, 0.17)  # muzzle
    # Nose: a ridge that grows towards the tip, then two wings.
    ridge = _step(0.30, -0.16, pz) * _step(-0.29, -0.19, pz)
    push += (0.04 + 0.15 * _step(0.25, -0.17, pz)) * ridge * np.exp(-((px / (0.07 + 0.03 * ridge)) ** 2))
    push += 0.05 * _bump(px, pz, 0, -0.17, 0.105, 0.085)
    push += 0.060 * _bump(ax, pz, 0.108, -0.200, 0.052, 0.052)
    push -= 0.040 * _bump(ax, pz, 0.052, -0.262, 0.026, 0.018)  # nostrils
    push += 0.018 * _bump(ax, pz, 0.31, 0.235, 0.17, 0.030)  # fold above the eye
    push -= 0.014 * _bump(ax - 0.10 * (-0.25 - pz), pz, 0.215, -0.33, 0.028, 0.13)  # smile line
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
    opened[..., 2] -= 0.155 * jaw
    opened[..., 1] += 0.03 * jaw
    lift = (1 - along[:, None]) * curve * face * np.exp(-(((zc - MOUTH_Z) / 0.10) ** 2))
    opened[..., 2] += 0.03 * lift
    near = face * np.exp(-(((zc - MOUTH_Z) / 0.17) ** 2) - (ax / 0.42) ** 4)
    smile = p.copy()
    smile[..., 0] += 0.075 * np.sign(p[..., 0]) * near * _step(0.05, 0.28, ax)
    smile[..., 2] += 0.12 * near * _step(0.10, 0.30, ax)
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
    _paint(o, p, d)
    o.shape_key_add(name="Basis")
    for name, shape in (("open", opened), ("smile", smile), ("pucker", pucker)):
        key = o.shape_key_add(name=name)
        key.data.foreach_set("co", shape.reshape(-1))
    return o


def _paint(o, p, d):
    """Colour per point: warm cheeks and nose, a light beard shadow, darker nostrils and lips."""
    x, z = p[..., 0], p[..., 2]
    ax, front = np.abs(x), _step(0.0, 0.4, -d[..., 1])
    c = np.broadcast_to(np.array(SKIN), (*x.shape, 3)).copy()

    def tint(mask, colour):
        c[:] = c * (1 - mask[..., None]) + c * np.array(colour) * mask[..., None]

    warm = 0.55 * _bump(ax, z, 0.40, -0.16, 0.18, 0.15) + 0.6 * _bump(x, z, 0, -0.17, 0.13, 0.10)
    tint(np.clip(warm * front, 0, 1), (1.18, 0.86, 0.82))
    beard = _step(-0.26, -0.46, z - 0.35 * np.clip(ax - 0.35, 0, 1)) * _step(-0.25, 0.05, -d[..., 1])
    beard = np.maximum(beard, 0.8 * _bump(x, z, 0, -0.355, 0.21, 0.045) * front)
    tint(0.42 * beard, (0.66, 0.70, 0.78))
    tint(0.35 * _bump(ax, z, 0.30, -0.06, 0.15, 0.045) * front, (0.80, 0.74, 0.76))
    tint(np.clip(_bump(ax, z, 0.052, -0.268, 0.030, 0.018) * front, 0, 1), (0.16, 0.10, 0.09))
    wide = np.sqrt(np.clip(1 - (ax / (MOUTH_W + 0.01)) ** 2, 0, 1)) + 1e-6
    lip = np.where(z > MOUTH_Z, (z - MOUTH_Z) / 0.066, (MOUTH_Z - z) / 0.088) / wide
    tint(_step(1.12, 0.80, lip) * (ax < MOUTH_W + 0.01) * front, (0.80, 0.52, 0.55))
    me = o.data
    tone = me.color_attributes.new("tone", "FLOAT_COLOR", "POINT")
    tone.data.foreach_set(
        "color", np.concatenate([c, np.ones((*x.shape, 1))], -1).reshape(-1).astype(np.float32)
    )
    rest = me.attributes.new("rest", "FLOAT_VECTOR", "POINT")
    rest.data.foreach_set("vector", p.reshape(-1).astype(np.float32))


def _hair(mat, strand):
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
    top = _step(0.42, 0.80, z)
    volume = 0.022 + 0.235 * top * (0.65 + 0.35 * _step(0.05, -0.25, part))
    volume += 0.19 * _step(0.35, -0.35, part) * _step(0.55, 0.9, z) * _step(0.1, 0.65, -y)
    sweep = 1.0 * x + 0.55 * np.sin(2.2 * y + 0.6) + 0.35 * z
    flow = np.where(z > 0.55, y * 0.75 + 0.45 * x**2 - 0.75 * x, 0.8 * y + 0.35 * z)
    strands = 0.5 * np.sin(flow * 62 + 3 * np.sin(sweep * 4)) + 0.3 * np.sin(
        flow * 117 + 2 * np.sin(sweep * 7)
    )
    locks = np.sin(flow * 15 + 2.4 * np.sin(sweep * 3.4)) + 0.5 * np.sin(
        flow * 27 + 2 * np.sin(sweep * 5 + 1)
    )
    volume = volume + (0.002 + 0.006 * top) * strands + 0.046 * locks * top
    n = d / np.linalg.norm(d, axis=-1, keepdims=True)
    guide = _grid(p + n * (volume * grow - 0.02 * (1 - grow))[..., None], rows, cols, "guide", [mat])
    tree = _tree(guide)
    bpy.data.objects.remove(guide)
    under = _step(-0.01, 0.07, z - line)
    base = _grid(
        p + n * (np.maximum(volume - 0.030, 0.012) * under - 0.10 * (1 - under))[..., None],
        rows,
        cols,
        "hair",
        [mat],
    )

    rng = np.random.default_rng(7)
    area = np.sin(t)[:, None].repeat(cols, 1)
    chance = area * _step(-0.015, 0.05, z - line) * np.where(z > 0.45, 1.0, 0.75)
    pick = rng.choice(rows * cols, HAIRS, p=(chance / chance.sum()).reshape(-1))
    root = (p + n * (volume * grow)[..., None] * 0.80).reshape(-1, 3)[pick] + rng.normal(0, 0.006, (HAIRS, 3))
    rx, ry, rz, up = root[:, 0], root[:, 1], root[:, 2], top.reshape(-1)[pick]
    # The top is swept up and across from the parting. The sides are short and lie back.
    wave = 0.55 * np.sin(rx * 9 + 2.1 * np.sin(ry * 5)) + 0.35 * np.sin(ry * 13 + rx * 6)
    over = np.stack([np.where(rx > 0.34, 0.75, -0.80) + 0.30 * wave, 0.75 + 0.35 * wave, 0.25 + 0 * rx], -1)
    back = np.stack([0 * rx, 0.55 + 0 * rx, -0.75 + 0 * rx], -1)
    way = over * up[:, None] + back * (1 - up[:, None]) + rng.normal(0, 0.09, (HAIRS, 3))
    fade = _step(-0.15, 0.55, rz)
    length = (0.030 + 0.075 * fade) * (1 - up) + up * rng.uniform(0.26, 0.46, HAIRS)
    lift = (
        0.006
        + 0.012 * rng.random(HAIRS)
        + up
        * (
            0.016 * rng.random(HAIRS)
            + 0.045 * np.clip(wave, 0, 1)
            + 0.05 * _step(-0.25, -0.62, ry)
            + 0.02 * (rng.random(HAIRS) > 0.99)
        )
    )
    steps = 7
    lines = _comb(tree, root, way / np.linalg.norm(way, axis=-1, keepdims=True), length, lift, steps)
    return [base, _hairs("strands", lines, 0.0060 * np.linspace(1, 0.30, steps) ** 0.7, strand)]


def _brows(head, strand):
    """Eyebrow hairs, laid on the face."""
    tree, rng, count = _tree(head), np.random.default_rng(3), 620
    roots, ways, lengths = [], [], []
    for side in (-1, 1):
        for _ in range(count):
            f = rng.random() ** 0.9
            x = 0.12 + 0.40 * f
            z = (
                0.38
                + 0.066 * math.sin(min(1, f * 1.45) * math.pi / 2)
                - 0.061 * max(0, f - 0.62) ** 1.1 * 2.6
            )
            thick = 0.044 * (1 - 0.72 * f**2)
            roots.append(
                tuple(tree.find_nearest(Vector((side * x, -0.85, z + rng.uniform(-thick, thick))))[0])
            )
            tilt = 1.0 - 1.35 * f + rng.normal(0, 0.16)
            ways.append(Vector((side * 1.0, 0.1, tilt)).normalized())
            lengths.append(rng.uniform(0.055, 0.095))
    lines = _comb(tree, roots, ways, lengths, rng.uniform(0.006, 0.016, 2 * count), 5)
    return _hairs("brows", lines, 0.0040 * np.linspace(1, 0.2, 5), strand)


def _lashes(lid, r, strand):
    rng, lines = np.random.default_rng(5), []
    for t in np.linspace(0.30, math.pi - 0.30, 54):
        a = np.array([math.cos(t), -math.sin(t), 0.0]) * r
        out = np.array([math.cos(t) * 0.55, -1.0, 0.0])
        size = rng.uniform(0.022, 0.032) * (0.7 + 0.3 * math.sin(t))
        lines.append(
            [a + out * size * k + np.array([0, 0, size * 1.1 * k**2.2]) for k in np.linspace(0, 1, 5)]
        )
    o = _hairs("lashes", np.array(lines), 0.0040 * np.linspace(1, 0.3, 5), strand)
    o.parent = lid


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
        r = 0.18
        eye = _sphere("eye", r, (ex, ey, ez), mats["iris"])
        eye.rotation_euler = (-0.055, 0, 0.065 - side * 0.035)
        parts.append(eye)
        parts.append(_sphere("glint", 0.009, (ex - 0.014, ey - r, ez + 0.023), mats["glint"]))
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
            lid.rotation_euler = (-0.43 if upper else 0.43, side * -0.05, 0)
            parts.append(lid)
            if upper:
                lids.append(lid)
                _lashes(lid, rad, mats["strand"])
        ear = _sphere("ear", 0.2, (side * 0.755, 0.06, 0.0), mats["skin"], (0.36, 0.72, 1.12))
        ear.rotation_euler = (0.16, side * 0.12, side * -0.38)
        parts.append(ear)
        rim = [
            (side * (0.80 + 0.012 * math.sin(t)), 0.03 - 0.105 * math.cos(t), 0.015 + 0.185 * math.sin(t))
            for t in np.linspace(-1.2, 3.6, 12)
        ]
        parts.append(_curve("earrim", rim, 0.026, mats["skin"]))
        frame = _rounded(side * 0.325, 0.085, 0.265, 0.202, -0.905, 0.30)
        parts.append(_curve("frame", frame, 0.028, mats["frame"], cyclic=True))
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
            0.023,
            mats["frame"],
        )
    )
    # Upper teeth sit behind the lip and show only when the mouth opens.
    edge = 0.0
    for wide, tall in ((0.052, 0.074), (0.041, 0.066), (0.040, 0.069), (0.034, 0.058), (0.030, 0.050)):
        mid, edge = edge + wide / 2, edge + wide + 0.002
        for side in (-1, 1):
            bpy.ops.mesh.primitive_cube_add(
                size=1, location=(side * mid, -0.745 + 2.6 * mid**2, MOUTH_Z + 0.050 - tall / 2)
            )
            tooth = bpy.context.object
            tooth.scale = (wide, 0.045, tall)
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
            tooth.rotation_euler.z = side * math.atan(5.2 * mid)
            tooth.data.materials.append(mats["teeth"])
            bevel = tooth.modifiers.new("round", "BEVEL")
            bevel.width, bevel.segments = 0.014, 4
            tooth.data.polygons.foreach_set("use_smooth", np.ones(len(tooth.data.polygons), dtype=bool))
            parts.append(tooth)
    parts.append(_sphere("tongue", 0.105, (0, -0.54, MOUTH_Z - 0.11), mats["lip"], (1.1, 1, 0.42)))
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
    o = _grid(p, 70, cols, name, [mat])
    # Close both ends, so the part has an inside and can melt into another one.
    faces = [list(f.vertices) for f in o.data.polygons] + [
        list(range(cols)),
        list(range(69 * cols, 70 * cols)),
    ]
    me = bpy.data.meshes.new(name)
    me.from_pydata(p.reshape(-1, 3).tolist(), [], faces)
    me.materials.append(mat)
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    o.data = me
    return o


def _hand(mat):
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
    objs = [_curve("bone", pts, rad, mat, taper=tp) for pts, rad, tp in bones]
    palm = _sphere("palm", 0.21, (0.28, 0, 0.0), mat, (1.12, 0.95, 0.46))
    return _melt([palm, *objs], 0.014, 9)


def _wrinkle(me):
    """Cloth folds: tension lines from the armpits, soft creases at the waist and the sleeves."""
    co, no = np.empty(len(me.vertices) * 3), np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    me.vertices.foreach_get("normal", no)
    co, no = co.reshape(-1, 3), no.reshape(-1, 3)
    ax = np.abs(co[:, 0])
    warp = np.array([noise.noise(Vector((x * 1.6, y * 1.6, z * 1.1))) for x, y, z in co])
    small = np.array([noise.noise(Vector((x * 3.2 + 9, y * 3.2, z * 2.2))) for x, y, z in co])
    pull = _step(0.45, 1.05, ax) * _step(-1.75, -2.2, co[:, 2]) * _step(1.45, 1.05, ax)
    waist = _step(-2.6, -3.5, co[:, 2]) * (ax < 1.2)
    arm = _step(1.10, 1.30, ax) * _step(-2.0, -2.5, co[:, 2])
    fold = 0.020 * pull * np.sin(co[:, 2] * 7.0 + ax * 6.0 + warp * 5.5)
    fold += 0.014 * waist * np.sin(co[:, 2] * 5.5 + co[:, 0] * 1.6 + warp * 6.5)
    fold += 0.013 * arm * np.sin(co[:, 2] * 11 + co[:, 0] * 4 + warp * 5)
    fold += 0.004 * small
    fold *= _step(-1.38, -1.75, co[:, 2])
    me.vertices.foreach_set("co", (co + no * fold[:, None]).reshape(-1))
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    me.update()


def _hoodie(mats):
    # The inner tee follows the V of the open zipper and curves around the neck.
    u, v = np.meshgrid(np.linspace(-1, 1, 36), np.linspace(0, 1, 36))
    x = u * (0.025 + 0.40 * v)
    y = -0.69 + 0.23 * v**3 + 0.025 * u**2
    z = -2.19 + (0.78 + 0.095 * u**2) * v
    parts = [_grid(np.stack([x, y, z], -1), 36, 36, "tee", [mats["tee"]], closed=False)]
    for side in (-1, 1):
        edge = [
            (side * x, y, z)
            for x, y, z in [
                (0.02, 0.55, -1.20),
                (0.60, 0.45, -1.10),
                (0.78, 0.1, -1.24),
                (0.60, -0.34, -1.50),
                (0.25, -0.64, -1.98),
                (0.02, -0.67, -2.22),
            ]
        ]
        parts.append(_curve("hood", edge, 0.23, mats["shirt"], taper=[1, 1.35, 1.25, 0.88, 0.43, 0.15]))
        cord = [
            (side * x, y, z)
            for x, y, z in [
                (0.36, -0.73, -1.81),
                (0.33, -0.80, -2.01),
                (0.35, -0.77, -2.27),
                (0.37, -0.76, -2.52 + 0.09 * side),
            ]
        ]
        parts.append(_curve("cord", cord, 0.021, mats["cord"]))
        parts.append(_sphere("tip", 0.026, cord[-1], mats["zip"], (1, 1, 2.6)))
    parts.append(
        _curve(
            "zip",
            [(0, -0.695, -2.17), (0, -0.694, -2.74), (0, -0.60, -3.7), (0, -0.59, -5.9)],
            0.017,
            mats["zip"],
        )
    )
    parts.append(_sphere("pull", 0.048, (0, -0.74, -2.26), mats["zip"], (0.84, 0.48, 1.7)))
    # Four coloured panels form the R around the open play triangle.
    for color, points in [
        ("purple", [(9, 12), (24, 20), (24, 52), (9, 58)]),
        ("pink", [(24, 32), (39, 40), (57, 57), (37, 57), (24, 44)]),
        ("orchid", [(24, 34), (42, 24), (52, 30), (39, 40)]),
        ("lilac", [(9, 12), (18, 6), (38, 6), (52, 16), (52, 30), (24, 14), (24, 21)]),
    ]:
        mesh = bpy.data.meshes.new("emblem")
        mesh.from_pydata(
            [(0.51 + x * 0.0068, -0.595 + x * 0.0015, -2.13 - z * 0.0068) for x, z in points],
            [],
            [list(reversed(range(len(points))))],
        )
        mesh.materials.append(mats[color])
        patch = bpy.data.objects.new("emblem", mesh)
        bpy.context.scene.collection.objects.link(patch)
        parts.append(patch)
    return parts


def _body(mats, hoodie):
    """A fitted crew-neck T-shirt, bare forearms and a watch."""
    shirt = _loft(
        [
            (-1.30, 0.14, 0.43, 0.42),
            (-1.42, 0.14, 0.68, 0.50),
            (-1.56, 0.13, 1.00, 0.56),
            (-1.78, 0.10, 1.27, 0.62),
            (-2.2, 0.06, 1.30, 0.68),
            (-2.9, 0.05, 1.14, 0.66),
            (-3.8, 0.06, 1.02, 0.62),
            (-6.0, 0.06, 1.04, 0.62),
        ],
        "shirt",
        mats["shirt"],
        power=2.25,
    )
    ring = [
        (0.445 * math.cos(t), 0.14 + 0.43 * math.sin(t), -1.335 + 0.045 * math.sin(t))
        for t in np.linspace(0, 2 * math.pi, 48, endpoint=False)
    ]
    parts = [
        shirt,
        _loft(
            [
                (-0.55, 0.12, 0.33, 0.35),
                (-1.0, 0.14, 0.39, 0.38),
                (-1.35, 0.14, 0.415, 0.40),
                (-1.9, 0.10, 0.50, 0.42),
            ],
            "neck",
            mats["skin"],
            power=2.05,
        ),
        _curve("collar", ring, 0.045, mats["rib"], cyclic=True),
    ]
    sleeves = []
    for s in (-1, 1):
        path = [
            (s * 0.85, 0.10, -1.90),
            (s * 1.14, 0.10, -1.93),
            (s * 1.35, 0.09, -2.35),
            (s * 1.43, 0.07, -2.88),
        ]
        sleeves.append(_curve("sleeve", path, 0.40, mats["shirt"], taper=[0.72, 0.98, 0.97, 0.92]))
    parts[0] = _melt([shirt, *sleeves], 0.026, 14)
    _wrinkle(parts[0].data)
    sleeve = mats["shirt"] if hoodie else mats["skin"]
    parts += [
        _curve(
            "arm",
            [
                (-1.40, 0.08, -2.4),
                (-1.49, 0.06, -3.0),
                (-1.53, 0.0, -3.7),
                (-1.48, -0.18, -4.6),
                (-1.40, -0.4, -5.6),
            ],
            0.35 if hoodie else 0.29,
            sleeve,
            taper=[0.95, 1.0, 0.92, 0.95, 0.7],
        ),
        _curve(
            "arm",
            [(1.40, 0.08, -2.4), (1.50, 0.06, -3.0), (1.58, 0.02, -3.45), (1.61, -0.08, -3.70)],
            0.35 if hoodie else 0.29,
            sleeve,
            taper=[0.95, 1.0, 0.93, 0.90],
        ),
        _sphere("elbow", 0.315 if hoodie else 0.262, (1.61, -0.08, -3.70), sleeve),
    ]
    if hoodie:
        parts[0] = _melt([parts[0], *parts[-3:]], 0.022, 9)
        del parts[-3:]
        parts.extend(_hoodie(mats))
    else:
        badge = bpy.data.curves.new("print", "FONT")
        badge.body, badge.size, badge.align_x, badge.offset, badge.extrude = (
            "</>",
            0.40,
            "CENTER",
            0.012,
            0.004,
        )
        badge.materials.append(mats["print"])
        o = bpy.data.objects.new("print", badge)
        bpy.context.scene.collection.objects.link(o)
        o.location, o.rotation_euler = (0, -0.645, -2.42), (math.pi / 2, 0, 0)
        parts.append(o)
    # The forearm turns at the elbow, so the open hand can move while he talks.
    elbow = bpy.data.objects.new("elbow", None)
    bpy.context.scene.collection.objects.link(elbow)
    elbow.location = (1.61, -0.10, -3.70)
    fore = _curve(
        "forearm",
        [(0, 0, 0), (0.0, -0.40, 0.16), (0.02, -0.95, 0.42), (0.04, -1.36, 0.62)],
        0.27,
        mats["skin"],
        taper=[0.97, 1.02, 0.78, 0.56],
    )
    if hoodie:
        cuff = _curve(
            "rolled cuff",
            [(0, 0, 0), (0, -0.28, 0.12), (0, -0.50, 0.22)],
            0.34,
            sleeve,
            taper=[0.94, 1.05, 0.94],
        )
        cuff.parent = elbow
    watch = _curve(
        "watch", [(0.028, -1.12, 0.505), (0.034, -1.24, 0.562)], 0.186, mats["frame"], taper=[1.0, 0.95]
    )
    wrist = bpy.data.objects.new("wrist", None)
    bpy.context.scene.collection.objects.link(wrist)
    wrist.location, wrist.rotation_euler = (0.05, -1.36, 0.62), (0.35, -0.30, -0.75)
    hand = _hand(mats["skin"])
    hand.parent = wrist
    fore.parent = watch.parent = wrist.parent = elbow
    return [*parts, elbow], elbow, wrist


def build(seed, frames, fps, mouth, *, mejba=False):
    """Create the host and his motion. `mouth` is a list of [seconds, open, wide, round] from the voice."""
    mats = {
        "skin": _skin("skin"),
        "face": _skin("face", tone=True),
        "lips": _skin("lips", tone=True, lip=True),
        "lip": _mat("lip", (0.33, 0.105, 0.075), 0.42),
        "dark": _mat("mouth", (0.02, 0.004, 0.004), 0.9),
        "teeth": _mat("teeth", (0.82, 0.80, 0.74), 0.3, glow=0.05),
        "iris": _iris(),
        "glint": _mat("glint", (1, 1, 1), 0.2, glow=2.0),
        "hair": _mat("hair", HAIR, 0.75),
        "strand": _mat("strand", (0.0065, 0.0046, 0.0036), 0.55),
        "frame": _mat("frame", (0.008, 0.008, 0.012), 0.22, coat=0.8),
        "shirt": _cloth("shirt", (0.40, 0.43, 0.51)),
        "print": _mat("print", (0.72, 0.10, 0.018), 0.6),
        "rib": _cloth("rib", (0.37, 0.40, 0.48)),
    }
    if mejba:
        mats["shirt"] = _cloth("indigo", (0.021, 0.047, 0.20))
        mats["zip"] = _mat("zip", (0.35, 0.32, 0.46), 0.3, metal=0.55)
        mats["cord"] = _cloth("cord", (0.76, 0.72, 0.89))
        for name, color in [
            ("purple", (0.33, 0.008, 1)),
            ("pink", (1, 0.005, 0.45)),
            ("orchid", (0.66, 0.08, 1)),
            ("lilac", (0.83, 0.47, 1)),
        ]:
            mats[name] = _mat(name, color, 0.6, glow=0.50)
        mats["rib"] = _cloth("collar", (0.006, 0.004, 0.014))
        mats["tee"] = _cloth("tee", (0.16, 0.17, 0.24))
    _nodes(mats["strand"])[1].inputs["Specular IOR Level"].default_value = 0.22
    scene = bpy.context.scene
    scene.render.hair_type = "STRIP"
    root, neck = (bpy.data.objects.new(n, None) for n in ("host", "host-head"))
    for o in (root, neck):
        scene.collection.objects.link(o)
    neck.parent, neck.location = root, (0, 0.15, -0.85)
    head = _head([mats["face"], mats["lips"], mats["dark"]])
    parts, lids = _face_parts(mats)
    for o in [head, *_hair(mats["hair"], mats["strand"]), _brows(head, mats["strand"]), *parts]:
        o.parent = neck
        o.matrix_parent_inverse = neck.matrix_basis.inverted()
    if mejba:
        neck.scale = (1.04, 1.0, 1.06)
        neck.location.z += 0.015
    body, elbow, wrist = _body(mats, mejba)
    for o in body:
        o.parent = root
    _freeze([o for o in root.children_recursive if o.type in {"MESH", "CURVE", "FONT"} and o is not head])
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
        for name, value in (("open", wide_open), ("smile", 0.5 + 0.27 * wide), ("pucker", round_)):
            keys[name].value = value
            keys[name].keyframe_insert("value", frame=t * fps + 1)


def _live(rng, root, neck, lids, elbow, wrist, frames, fps, mouth):
    """Blinks, breathing and small head turns, so he never looks frozen."""
    total = frames / fps
    t, rest = rng.uniform(0.8, 2.2), lids[0].rotation_euler.x
    while t < total:
        for dt, x in ((0, rest), (0.07, rest + 0.96), (0.11, rest + 0.96), (0.22, rest)):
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
        elbow.rotation_euler = (rng.uniform(-0.45, -0.02), rng.uniform(-0.05, 0.05), rng.uniform(-0.22, 0.10))
        elbow.keyframe_insert("rotation_euler", frame=t * fps + 1)
        wrist.rotation_euler = (
            0.35 + rng.uniform(-0.2, 0.2),
            -0.30 + rng.uniform(-0.2, 0.15),
            -0.75 + rng.uniform(-0.1, 0.3),
        )
        wrist.keyframe_insert("rotation_euler", frame=t * fps + 1)
        t += rng.uniform(0.7, 1.3)
        glance = not glance and rng.random() < 0.3
