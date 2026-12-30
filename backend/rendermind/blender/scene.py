"""Trusted Blender template. Reads one JSON job (data only) and renders it.

Usage: blender --background --factory-startup --python scene.py -- job.json
"""

import json
import math
import random
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

JOB = json.loads(Path(sys.argv[-1]).read_text())
FPS = JOB["fps"]
FRAMES = JOB["frames"]
SCENE = JOB["scene"]
RNG = random.Random(SCENE["id"])  # noqa: S311
CX, CZ = 3.65, 0.0  # centre of the visual area
W, H = 6.2, 5.4

# The studio's own colours, by the names they have in frontend/app/globals.css. A test keeps them equal.
# "edge" exists only here: a box on the board needs one step more light than a line in the studio.
BRAND = {
    "ink": "#0a0605",
    "panel": "#140f0d",
    "raised": "#231a17",
    "line": "#3a2e29",
    "edge": "#5a4840",
    "text": "#faf6f3",
    "soft": "#c9beb7",
    "ember": "#ff7a3d",
    "clay": "#d9c8be",
    "amber": "#ffd45e",
}


def linear(code):
    """Blender works with linear light, a web colour does not."""
    parts = (int(code[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in parts)


NIGHT, SLAB, DIM, WHITE, MUTED, EMBER, CLAY, AMBER = (
    linear(BRAND[n]) for n in ("ink", "line", "edge", "text", "soft", "ember", "clay", "amber")
)
# White letters need a deeper fill than the bright brand colour used for lines and shapes.
PANEL = linear("#a3390f")
MEJBA = (SCENE.get("host") or {}).get("name", "").strip().casefold() == "engr mejba ahmed"
HOST = SCENE.get("host")
BOARD_X, BOARD_SCALE, BOARD_FLOOR = 4.20, 0.79, -3.08  # where the visual sits on the smart board

scene = bpy.context.scene
text_objects = []
visual_objects = []


def material(name, color, glow=0.0, rough=0.35, alpha=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = glow
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m


M = {
    "ember": material("ember", EMBER, 0.55),
    "clay": material("clay", CLAY, 0.45),
    "accent": material("accent", EMBER, 0.9),
    "white": material("white", WHITE, 0.9),
    "muted": material("muted", MUTED, 0.9),
    "panel": material("panel", PANEL, 0.45, 0.6),
    "slab": material("slab", SLAB, 0.25, 0.6),
    "dim": material("dim", DIM, 0.3, 0.6),
    "amber": material("amber", AMBER, 0.8),
    "dust": material("dust", tuple(c * 0.35 for c in EMBER), 0.8),
}
for name in ("panel", "slab", "dim"):
    M[name].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.12


def letters(name, color):
    """Letters give their own light, so a scene lamp can never wash them out."""
    m = bpy.data.materials.new(f"text-{name}")
    m.use_nodes = True
    nodes = m.node_tree.nodes
    glow = nodes.new("ShaderNodeEmission")
    glow.inputs["Color"].default_value = (*color, 1)
    clear, mix = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeMixShader")
    wire = m.node_tree.links.new
    wire(nodes.new("ShaderNodeObjectInfo").outputs["Alpha"], mix.inputs[0])
    wire(clear.outputs[0], mix.inputs[1])
    wire(glow.outputs[0], mix.inputs[2])
    wire(mix.outputs[0], nodes["Material Output"].inputs["Surface"])
    m.surface_render_method = "BLENDED"
    return m


for name, color in (
    ("white", WHITE),
    ("muted", MUTED),
    ("clay", CLAY),
    ("accent", EMBER),
    ("ink", NIGHT),
):
    M[f"text-{name}"] = letters(name, color)


def link(obj, mat, visual=True):
    if obj.name not in scene.collection.objects:
        for c in obj.users_collection:
            c.objects.unlink(obj)
        scene.collection.objects.link(obj)
    if mat:
        obj.data.materials.append(M[mat])
    if visual:
        visual_objects.append(obj)
    return obj


def f(seconds):
    return max(1, round(seconds * FPS) + 1)


def fade(obj, at, length=0.35):
    """Letters appear at their full size. Growing letters cannot be read and look cheap."""
    for t, alpha in ((0, 0.0), (at, 0.0), (at + length, 1.0)):
        obj.color = (1, 1, 1, alpha)
        obj.keyframe_insert("color", frame=f(t))
    return obj


def pop(obj, at, length=0.45):
    """Shapes grow from nothing with a small overshoot. Text fades in when its box is almost open."""
    if "rows" in obj:
        return fade(obj, at + 0.15)
    end = obj.scale.copy()
    for t, k in ((0, 0.0), (length * 0.7, 1.03), (length, 1.0)):
        obj.scale = end * max(k, 0.0001)
        obj.keyframe_insert("scale", frame=f(at + t))
    obj.scale = end
    return obj


def move(obj, points):
    for t, loc in points:
        obj.location = loc
        obj.keyframe_insert("location", frame=f(t))


def sphere(x, z, r, mat, y=0.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, z), segments=40, ring_count=20)
    bpy.ops.object.shade_smooth()
    return link(bpy.context.object, mat)


def box(x, z, w, h, mat, y=0.0, d=0.18, r=0.09):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z))
    o = bpy.context.object
    o.scale = (w, d, h)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel = o.modifiers.new("bevel", "BEVEL")
    bevel.width, bevel.segments = min(r, w / 2.2, h / 2.2, d / 2.2), 4
    return link(o, mat)


def rod(a, b, r, mat):
    a, b = Vector(a), Vector(b)
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=(b - a).length, location=(a + b) / 2, vertices=12)
    o = bpy.context.object
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = (b - a).to_track_quat("Z", "Y")
    return link(o, mat)


def arrow(a, b, mat="muted", r=0.028):
    a, b = Vector(a), Vector(b)
    way = (b - a).normalized()
    shaft = rod(a, b - way * 0.16, r, mat)
    bpy.ops.mesh.primitive_cone_add(radius1=0.095, radius2=0, depth=0.2, location=b - way * 0.1, vertices=24)
    head = bpy.context.object
    head.rotation_mode = "QUATERNION"
    head.rotation_quaternion = way.to_track_quat("Z", "Y")
    return shaft, link(head, mat)


FONT = {name: bpy.data.fonts.load(path) for name, path in JOB["fonts"].items()}
CAP = 0.716  # height of a capital letter, as a part of the font size
# Sizes are the true font size in scene units. Text on a diagram is scaled with the board.
LABEL, SMALL = 0.37, 0.29
EM, LEAD, _widths = {}, {}, {}


def _measure(body, font, space=1.0):
    d = _measure.curve
    d.body, d.font, d.size, d.space_character = body, FONT[font], EM.get(font, 1.0), space
    bpy.context.view_layer.update()
    return _measure.obj.dimensions.copy()


def ready():
    """Blender scales a font by its line box, so learn the real letter size of each weight once."""
    _measure.curve = bpy.data.curves.new("ruler", "FONT")
    _measure.obj = bpy.data.objects.new("ruler", _measure.curve)
    scene.collection.objects.link(_measure.obj)
    _measure.obj.hide_render = True
    for font in FONT:
        one = _measure("H", font).y
        LEAD[font] = _measure("H\nH", font).y - one
        EM[font] = CAP / one


def width_of(line, font, space):
    """Width of a line at font size 1."""
    total = 0.0
    for word in line.split(" "):
        key = (word, font, space)
        if key not in _widths:
            _widths[key] = _measure(word, font, space).x if word else 0.0
        total += _widths[key]
    return total + 0.25 * space * line.count(" ")


def wrap(body, font, space, limit):
    lines = []
    for word in body.split(" "):
        if lines and width_of(f"{lines[-1]} {word}", font, space) <= limit:
            lines[-1] += f" {word}"
        else:
            lines.append(word)
    return lines


def text(
    body,
    x,
    z,
    size,
    mat="white",
    align="CENTER",
    width=None,
    max_h=None,
    lines=1,
    y=-0.14,
    visual=True,
    font="medium",
    leading=1.22,
    space=1.0,
    top=False,
    group=None,
):
    """Wrap first, then shrink only when the words still do not fit.

    `z` is the middle of the capital letters, or their top edge when `top` is set.
    Texts in one `group` end with the same size.
    """
    limit = width or 1e9
    while True:
        rows = wrap(body, font, space, limit / size) if lines > 1 else [body]
        wide = max(width_of(r, font, space) for r in rows) * size > limit
        tall = max_h and (CAP + (len(rows) - 1) * leading) * size > max_h
        if not (wide or tall or len(rows) > lines) or size < 0.05:
            break
        size *= 0.97
    # Even line lengths read better than one long line and one lost word.
    for part in range(98, 0 if align == "CENTER" else 84, -2):
        tighter = wrap(body, font, space, limit / size * part / 100) if len(rows) > 1 else rows
        if len(tighter) != len(rows) or max(width_of(r, font, space) for r in tighter) * size > limit:
            break
        rows = tighter
    d = bpy.data.curves.new("text", "FONT")
    d.body, d.font, d.align_x, d.align_y = "\n".join(rows), FONT[font], align, "TOP_BASELINE"
    d.space_character, d.space_line = space, leading / (LEAD[font] * EM[font])
    o = bpy.data.objects.new("text", d)
    o.location, o.rotation_euler = (x, y, z), (math.pi / 2, 0, 0)
    link(o, None, visual)
    d.materials.append(M[f"text-{mat}"])
    text_objects.append(o)
    o["rows"], o["z"], o["leading"], o["top"], o["font"], o["group"] = (
        len(rows),
        z,
        leading,
        top,
        font,
        group or "",
    )
    resize(o, size)
    bpy.context.view_layer.update()
    return o


def height_of(o):
    """From the top of the first capital letters to the last baseline."""
    return (CAP + (o["rows"] - 1) * o["leading"]) * o["size"]


def resize(o, size):
    o["size"] = size
    o.data.size = size * EM[o["font"]]
    o.location.z = o["z"] - CAP * size + (0 if o["top"] else height_of(o) / 2)


def even_sizes():
    """Labels of one kind share one size, set by the label that needs the most room."""
    groups = {}
    for o in text_objects:
        if o["group"]:
            groups.setdefault(o["group"], []).append(o)
    for members in groups.values():
        size = min(o["size"] for o in members)
        for o in members:
            resize(o, size)


def label(body, x, z, width, height=0.8, mat="white", y=-0.14, on=None, size=LABEL, group="label", **more):
    """A diagram label. `on` is the box colour behind it."""
    mat = "ink" if on in ("clay", "amber") else mat
    # Dark letters on a light box look thinner than light letters on a dark one.
    more = {
        "lines": 3,
        "font": "bold" if mat == "ink" else "semibold",
        "leading": 1.12,
        "space": 1.01,
        **more,
    }
    return text(body, x, z, size, mat, width=width, max_h=height, y=y, group=group, **more)


def pulse(path, start, period, mat="amber", r=0.075):
    """A signal that travels along a path until the scene ends."""
    total = FRAMES / FPS
    o = sphere(path[0][0], path[0][2], r, mat, path[0][1])
    legs = len(path) - 1
    t = start
    o.scale = (0.0001,) * 3
    o.keyframe_insert("scale", frame=f(max(0, start - 0.05)))
    o.scale = (1, 1, 1)
    o.keyframe_insert("scale", frame=f(start))
    while t < total:
        move(o, [(t + period * 0.88 * i / legs, p) for i, p in enumerate(path)])
        t += period
        o.location = path[0]
        o.keyframe_insert("location", frame=f(t) - 1)


T0 = 0.9  # visuals start after the title


def network(v):
    layers, hi, n = v["layers"], v["highlight"], len(v["layers"])
    xs = [CX - W * 0.40 + W * 0.80 * i / (n - 1) for i in range(n)]
    nodes = [[(x, 0.0, CZ + 0.15 + (c - 1) * 0.42 - j * 0.84) for j in range(c)] for x, c in zip(xs, layers)]
    for i in range(n - 1):
        for a in nodes[i]:
            for b in nodes[i + 1]:
                pop(
                    rod(a, b, 0.024 if hi == "edges" else 0.012, "amber" if hi == "edges" else "dim"),
                    T0 + 0.35 * i + 0.3,
                )
    for i, layer in enumerate(nodes):
        role = "input" if i == 0 else "output" if i == n - 1 else "hidden"
        lit = hi in (role, "nodes")
        for j, p in enumerate(layer):
            mat = (
                "amber"
                if lit
                else ("dim" if hi in ("input", "hidden", "output") else ("ember" if i % 2 else "clay"))
            )
            pop(sphere(p[0], p[2], 0.27, mat), T0 + 0.35 * i + 0.05 * j)
        if role != "hidden" or i == (n - 1) // 2 or n == 3:
            lit_label = lit or hi in ("none", "nodes", "edges")
            name = label(role.capitalize(), xs[i], CZ - 2.5, 1.9, mat="white" if lit_label else "muted")
            pop(name, T0 + 0.35 * i)
    for k in range(4):
        path = [RNG.choice(layer) for layer in nodes]
        pulse(
            [(x, -0.3, z) for x, _, z in path],
            T0 + 0.35 * n + 0.5 + k * 0.35,
            2.4,
            "white" if hi != "none" else "amber",
        )


def table(v):
    rows = v["rows"]
    cols, count = len(rows[0]), len(rows)
    cw, rh = W / cols, min(1.2, H / count)
    top = CZ + rh * (count - 1) / 2
    for r, row in enumerate(rows):
        for c, cell in enumerate(row):
            x, z = CX - W / 2 + cw * (c + 0.5), top - r * rh
            at = T0 + 0.18 * r + 0.08 * c
            pop(box(x, z, cw - 0.1, rh - 0.1, "panel" if r == 0 else "slab"), at)
            pop(label(cell, x, z, cw - 0.36, rh - 0.3), at + 0.1)


def clusters(v):
    groups = v["groups"]
    n = len(groups)
    spots = {
        1: [(0, 0.2)],
        2: [(-1.55, 0.2), (1.55, 0.2)],
        3: [(-1.7, 1.25), (1.7, 1.25), (0, -1.35)],
        4: [(-1.6, 1.4), (1.6, 1.4), (-1.6, -1.2), (1.6, -1.2)],
    }[n]
    mats = ["ember", "clay", "amber", "muted"]
    for g, (dx, dz) in enumerate(spots):
        for i in range(max(9, 30 // n)):
            a, r = RNG.uniform(0, math.tau), 0.72 * math.sqrt(RNG.random())
            home = (CX + dx + r * math.cos(a), RNG.uniform(-0.3, 0.3), CZ + dz + r * math.sin(a) * 0.85)
            loose = (CX + RNG.uniform(-2.7, 2.7), home[1], CZ + RNG.uniform(-1.9, 2.3))
            o = sphere(loose[0], loose[2], 0.12, mats[g] if v["sorted"] else "muted", home[1])
            pop(o, T0 + 0.02 * i)
            if v["sorted"]:
                move(o, [(T0 + 1.0, loose), (T0 + 2.4, home)])
            else:
                away = (loose[0] + RNG.uniform(-0.3, 0.3), loose[1], loose[2] + RNG.uniform(-0.25, 0.25))
                move(o, [(T0 + 0.6, loose), (FRAMES / FPS, away)])
        if v["sorted"]:
            pop(label(groups[g], CX + dx, CZ + dz - 1.08, 2.95, 0.7), T0 + 2.4)
    if not v["sorted"]:
        pop(label("  ·  ".join(groups), CX, CZ - 2.45, W, 0.75, lines=2), T0 + 0.8)
    if v["query"]:
        target = (CX + spots[0][0], -0.6, CZ + spots[0][1])
        q = sphere(CX, CZ - 0.1, 0.19, "white", -0.6)
        pop(q, T0 + 2.6)
        move(q, [(T0 + 3.0, (CX, -0.6, CZ - 0.1)), (T0 + 4.2, target)])


def flow(v):
    steps, n = v["steps"], len(v["steps"])
    if v["loop"] and n > 2:
        rx, rz = 1.85, 2.1
        spots = {
            3: [(0, 2.1), (1.8, -1.2), (-1.8, -1.2)],
            4: [(0, 2.1), (1.85, 0), (0, -2.1), (-1.85, 0)],
            5: [(0, 2.1), (1.85, 0.6), (1.38, -1.6), (-1.38, -1.6), (-1.85, 0.6)],
        }[n]
        pts = [(CX + x, 0, CZ + z) for x, z in spots]
        bw, bh = 2.5, 1.12
        ring = [
            (CX + rx * math.sin(math.tau * i / 48), 0.2, CZ + rz * math.cos(math.tau * i / 48))
            for i in range(49)
        ]
        for i in range(48):
            pop(rod(ring[i], ring[i + 1], 0.025, "muted"), T0 + 0.02 * i, 0.2)
        track = [(x, 0.05, z) for x, _, z in ring]
    else:
        gap = H / n
        pts = [(CX, 0, CZ + H / 2 - gap * (i + 0.5)) for i in range(n)]
        bw, bh = 5.0, min(1.05, gap * 0.68)
        for i in range(n - 1):
            for part in arrow((CX, 0, pts[i][2] - bh / 2 - 0.02), (CX, 0, pts[i + 1][2] + bh / 2 + 0.02)):
                pop(part, T0 + 0.45 * i + 0.4)
        track = [(CX - bw / 2 - 0.25, -0.1, p[2]) for p in pts]
        if v["loop"]:
            side = CX + bw / 2 + 0.45
            a, b = pts[-1][2], pts[0][2]
            for part in (
                rod((CX + bw / 2, 0, a), (side, 0, a), 0.028, "muted"),
                rod((side, 0, a), (side, 0, b), 0.028, "muted"),
                *arrow((side, 0, b), (CX + bw / 2 + 0.02, 0, b)),
            ):
                pop(part, T0 + 0.45 * n + 0.3)
    for i, (x, _, z) in enumerate(pts):
        at = T0 + 0.45 * i
        pop(box(x, z, bw, bh, "panel" if i % 2 == 0 else "slab", d=0.26), at)
        pop(label(steps[i], x, z, bw - 0.36, bh - 0.26, y=-0.18), at + 0.1)
    pulse(track, T0 + 0.45 * n + 0.6, 3.2)


def bars(v):
    items, n = v["items"], len(v["items"])
    gap, base = W / n, CZ - 1.2
    rod((CX - W / 2, 0, base), (CX + W / 2, 0, base), 0.02, "muted")
    for i, it in enumerate(items):
        x, h = CX - W / 2 + gap * (i + 0.5), max(0.25, it["value"] * 3.7)
        o = box(x, base + h / 2, gap * 0.56, h, "clay" if i % 2 else "ember", d=0.45)
        o.scale.z = 0.001
        o.location.z = base
        o.keyframe_insert("scale", frame=f(T0 + 0.25 * i))
        o.keyframe_insert("location", frame=f(T0 + 0.25 * i))
        o.scale.z = 1
        o.location.z = base + h / 2
        o.keyframe_insert("scale", frame=f(T0 + 0.25 * i + 0.8))
        o.keyframe_insert("location", frame=f(T0 + 0.25 * i + 0.8))
        pop(label(it["label"], x, base - 0.62, gap - 0.14), T0 + 0.25 * i)
    text("Illustrative, not measured data", CX, CZ - 2.5, SMALL, "muted", width=W)


def tokens(v):
    words, n = v["tokens"], len(v["tokens"])
    # A long word gets a wide tile, so every word keeps the same letter size.
    needs = [width_of(w, "semibold", 1.01) * LABEL + 0.42 for w in words]
    spread = max(1.0, W / sum(needs)) if W / sum(needs) < 1.35 else 1.35
    wide = [w * (spread if spread > 1 else W / sum(needs)) for w in needs]
    left = CX - sum(wide) / 2
    xs, z = [left + sum(wide[:i]) + wide[i] / 2 for i in range(n)], CZ - 0.7
    for i, word in enumerate(words):
        hidden = v["hidden_index"] == i
        at = T0 + 0.28 * i
        pop(box(xs[i], z, wide[i] - 0.1, 1.0, "amber" if hidden else "slab", d=0.24), at)
        if hidden:
            q = text("?", xs[i], z, 0.5, "ink", y=-0.2, font="bold")
            pop(q, at + 0.1)
            reveal = max(T0 + 0.28 * n + 1.2, FRAMES / FPS * 0.55)
            q.keyframe_insert("scale", frame=f(reveal))
            q.scale = (0.0001,) * 3
            q.keyframe_insert("scale", frame=f(reveal + 0.2))
            pop(label(word, xs[i], z, wide[i] - 0.3, y=-0.2, on="amber"), reveal + 0.2)
        else:
            pop(label(word, xs[i], z, wide[i] - 0.3, y=-0.2), at + 0.1)
    for k, item in enumerate(v["links"]):
        a, b = item["source"], item["target"]
        if a == b:
            continue
        rise = 0.55 + 0.34 * abs(a - b)
        arc = [
            (xs[a] + (xs[b] - xs[a]) * s / 20, -0.05, z + 0.5 + rise * math.sin(math.pi * s / 20))
            for s in range(21)
        ]
        for s in range(20):
            pop(
                rod(arc[s], arc[s + 1], 0.026, "clay" if k % 2 else "ember"),
                T0 + 0.28 * n + 0.3 * k + 0.02 * s,
                0.15,
            )
        pulse(arc, T0 + 0.28 * n + 0.8 + 0.3 * k, 2.2, "white", 0.06)


def denoise(v):
    n, total = 150, FRAMES / FPS
    for i in range(n):
        a = math.tau * (i // 5) / (n / 5) + 0.1 * (i % 5)
        ring = 0.5 + 0.34 * (i % 5)
        end = (CX + ring * math.cos(a), 0, CZ + 0.25 + ring * math.sin(a))
        start = (CX + RNG.uniform(-2.9, 2.9), RNG.uniform(-0.4, 0.4), CZ + 0.25 + RNG.uniform(-2.1, 2.1))
        o = sphere(start[0], start[2], 0.075, "clay" if i % 5 > 2 else "ember", start[1])
        pop(o, T0 + 0.003 * i, 0.3)
        move(o, [(T0 + 1.2, start), (max(T0 + 3.2, total * 0.6), end)])
    pop(label(f"{v['start']}  →  {v['end']}", CX, CZ - 2.5, W, lines=1), T0 + 0.8)


def filter_grid(v):
    n, cell = 7, 0.44
    left, out = CX - 1.75, CX + 2.05
    art = {(r, c) for r in range(n) for c in range(n) if c == 3 or r == 3}
    for r in range(n):
        for c in range(n):
            o = box(
                left + (c - 3) * cell,
                CZ + 0.3 + (3 - r) * cell,
                cell - 0.05,
                cell - 0.05,
                "clay" if (r, c) in art else "slab",
                d=0.12,
                r=0.04,
            )
            pop(o, T0 + 0.012 * (r * n + c), 0.25)
    stops = [(r, c) for r in (1, 3, 5) for c in (1, 3, 5)]
    pace = max(0.35, (FRAMES / FPS - T0 - 2.2) / 9)
    t = T0 + 1.2
    frame = [
        box(left, 0, 3 * cell + 0.1, 0.07, "amber", -0.2, 0.08, 0.02),
        box(left, 0, 3 * cell + 0.1, 0.07, "amber", -0.2, 0.08, 0.02),
        box(left, 0, 0.07, 3 * cell + 0.1, "amber", -0.2, 0.08, 0.02),
        box(left, 0, 0.07, 3 * cell + 0.1, "amber", -0.2, 0.08, 0.02),
    ]
    half = 1.5 * cell + 0.03
    for o, (dx, dz) in zip(frame, ((0, half), (0, -half), (-half, 0), (half, 0))):
        pop(o, T0 + 0.9)
        keys = []
        for i, (r, c) in enumerate(stops):
            p = (left + (c - 3) * cell + dx, -0.2, CZ + 0.3 + (3 - r) * cell + dz)
            keys += [(t + i * pace, p), (t + (i + 0.7) * pace, p)]
        move(o, keys)
    for i, (r, c) in enumerate(stops):
        hits = sum((r + a, c + b) in art for a in (-1, 0, 1) for b in (-1, 0, 1))
        x, z = out + (i % 3 - 1) * 0.62, CZ + 0.3 + (1 - i // 3) * 0.62
        pop(
            box(x, z, 0.56, 0.56, "dim" if hits < 3 else "ember" if hits < 5 else "amber", d=0.2),
            t + (i + 0.5) * pace,
            0.3,
        )
    label(v["input_label"], left, CZ - 1.95, 3.0)
    label(v["output_label"], out, CZ - 1.95, 2.1)


def versus(v):
    for side, name, points, mat in (
        (-1, v["left"], v["left_points"], "panel"),
        (1, v["right"], v["right_points"], "clay"),
    ):
        x = CX + side * W * 0.255
        delay = 0.0 if side < 0 else 0.6
        rows = max(len(v["left_points"]), len(v["right_points"]))
        tall = 1.45 + 1.12 * rows
        high = CZ + tall / 2
        pop(box(x, CZ, W * 0.485, tall, "slab", 0.1), T0 + delay)
        pop(box(x, high - 0.68, W * 0.485 - 0.26, 1.02, mat, -0.02), T0 + delay + 0.15)
        pop(label(name, x, high - 0.68, W * 0.485 - 0.6, on=mat, group="head", lines=2), T0 + delay + 0.25)
        for i, p in enumerate(points):
            z = high - 1.82 - i * 1.12
            pop(
                sphere(x - W * 0.2, z, 0.075, "ember" if side < 0 else "clay", -0.05),
                T0 + delay + 0.7 + 0.4 * i,
            )
            o = label(
                p,
                x - W * 0.2 + 0.2,
                z,
                W * 0.4425 - 0.38,
                1.0,
                size=0.32,
                align="LEFT",
                font="medium",
                leading=1.18,
            )
            pop(o, T0 + delay + 0.7 + 0.4 * i)


def nested(v):
    labels, n = v["labels"], len(v["labels"])
    for i, name in enumerate(labels):
        k = 1 - i / n
        w, h = W * (0.34 + 0.66 * k), H * (0.22 + 0.72 * k)
        bottom = CZ - H * 0.47 + 0.16 * i
        z = bottom + h / 2
        y = -0.22 * i
        fill = ("slab", "dim", "panel", "clay")[i if n > 2 else i * 2]
        pop(box(CX, z, w, h, fill, y, 0.2, 0.09), T0 + 0.55 * i)
        inner = H * (0.22 + 0.72 * (1 - (i + 1) / n)) + 0.16 if i < n - 1 else 0
        room = h - inner
        o = label(name, CX, bottom + (h + inner) / 2, w - 0.4, room - 0.24, y=y - 0.14, on=fill)
        pop(o, T0 + 0.55 * i + 0.2)


def hub(v):
    spokes, n = v["spokes"], len(v["spokes"])
    spots = {
        2: [(0, 1.75), (0, -1.75)],
        3: [(0, 1.85), (1.75, -1.7), (-1.75, -1.7)],
        4: [(1.75, 1.7), (1.75, -1.7), (-1.75, -1.7), (-1.75, 1.7)],
        5: [(0, 2.2), (1.87, 1.1), (1.5, -1.7), (-1.5, -1.7), (-1.87, 1.1)],
        6: [(0, 2.2), (1.87, 1.1), (1.87, -1.1), (0, -2.2), (-1.87, -1.1), (-1.87, 1.1)],
    }[n]
    bw, bh = (2.45, 0.92) if n > 4 else (2.75, 1.12)
    for i, (s, (dx, dz)) in enumerate(zip(spokes, spots)):
        x, z = CX + dx, CZ + dz
        at = T0 + 0.5 + 0.3 * i
        pop(rod((CX, 0.2, CZ), (x, 0.2, z), 0.026, "muted"), at)
        pop(box(x, z, bw, bh, "slab" if i % 2 else "dim", d=0.24), at + 0.1)
        pop(label(s, x, z, bw - 0.28, bh - 0.18, y=-0.18), at + 0.2)
        pulse([(CX, 0.1, CZ), (x, 0.1, z)], T0 + 0.6 + 0.3 * n + 0.4 * i, 2.0 + 0.1 * i)
    pop(box(CX, CZ, 2.6, 0.96, "panel", -0.05, 0.34), T0)
    pop(label(v["centre"], CX, CZ, 2.36, 0.78, y=-0.28, group="centre", font="bold"), T0 + 0.1)


def tagged(v):
    n = len(v["items"])
    gap = min(1.25, H / n)
    for i, (item, tag) in enumerate(zip(v["items"], v["tags"])):
        z = CZ + gap * (n - 1) / 2 - i * gap
        at = T0 + 0.3 * i
        pop(box(CX - 1.4, z, 3.4, gap * 0.8, "slab"), at)
        pop(label(item, CX - 1.4, z, 3.05, gap * 0.8 - 0.24), at + 0.1)
        rod((CX + 0.3, 0, z), (CX + 0.75, 0, z), 0.024, "muted")
        late = T0 + 0.3 * n + 0.5 * i
        fill = "clay" if tag else "dim"
        pop(box(CX + 1.88, z, 2.4, gap * 0.8, fill), late)
        pop(label(tag or "No answer", CX + 1.88, z, 2.1, gap * 0.8 - 0.24, on=fill), late + 0.1)


def backdrop():
    world = bpy.data.worlds.new("world")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (*NIGHT, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    total = FRAMES / FPS
    for _ in range(46):
        while True:
            x, y, z = RNG.uniform(-13, 13), RNG.uniform(4, 12), RNG.uniform(-7, 7)
            near = 15 / (15 + y)
            # A speck beside a word looks like punctuation, so the text area stays clear.
            if not (-7.6 < x * near < 0.5 and -2.4 < z * near < 3.4):
                break
        bpy.ops.mesh.primitive_ico_sphere_add(
            radius=RNG.uniform(0.015, 0.05), location=(x, y, z), subdivisions=2
        )
        o = link(bpy.context.object, "dust", False)
        move(o, [(0, (x, y, z)), (total, (x + RNG.uniform(-0.5, 0.5), y, z + RNG.uniform(0.2, 0.7)))])
    for loc, energy, size, color in (
        ((-5, -9, 7), 700, 6, (1, 0.94, 0.89)),
        ((9, -5, 3), 420, 4, (1, 0.60, 0.38)),
        ((2, 5, -6), 300, 5, (1, 0.36, 0.14)),
    ):
        d = bpy.data.lights.new("area", "AREA")
        d.energy, d.size, d.color = energy, size, color
        o = bpy.data.objects.new("area", d)
        o.location = loc
        o.rotation_euler = (Vector((1, 0, 0)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(o)


def classroom(top):
    """The host stands at the left. The term, the definition and the visual share a smart board."""
    sys.path.insert(0, str(Path(__file__).parent))
    import presenter

    holder = bpy.data.objects.new("board", None)
    scene.collection.objects.link(holder)
    scale = min(BOARD_SCALE, (top - BOARD_FLOOR) / H)
    holder.scale = (scale,) * 3
    holder.location = (BOARD_X - CX * scale, 0, (top + BOARD_FLOOR) / 2 - CZ * scale)
    for o in visual_objects:
        if o.parent is None:
            o.parent = holder
    material("board", linear(BRAND["panel"]), 0.35, 0.8)
    M["board"] = bpy.data.materials["board"]
    M["board"].node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0.08
    M["edge"] = material("edge", SLAB, 0.9)
    box(2.33, 0, 10.0, 7.72, "edge", y=0.72, d=0.10, r=0.16)
    box(2.33, 0, 9.92, 7.64, "board", y=0.66, d=0.12, r=0.15)
    del visual_objects[-2:]

    root = presenter.build(SCENE["id"], FRAMES, FPS, JOB["mouth"], mejba=MEJBA)
    root.location, root.scale = (-4.92, -0.7, 1.30), (0.96,) * 3
    if MEJBA:
        root.location, root.scale = (-4.94, -0.55, 1.55), (1.01,) * 3
    # Moving soft shadows cost most of the render time, so only the key light on the host casts them.
    for o in scene.objects:
        if o.type == "LIGHT":
            o.data.use_shadow = False
    for loc, energy, size, color in (
        ((-7.2, -5.6, 3.8), 470, 3.6, (1, 0.93, 0.85)),
        ((-2.4, -5.4, 1.6), 150, 3.0, (1, 0.90, 0.84)),
        ((-7.2, 2.6, 3.4), 260, 1.6, (1, 0.42, 0.18)),
        ((-3.4, 2.2, 4.4), 220, 1.6, (1, 0.66, 0.44)),
    ):
        d = bpy.data.lights.new("host-light", "AREA")
        d.energy, d.size, d.color = energy, size, color
        d.spread, d.use_shadow = 1.3, energy == 470
        o = bpy.data.objects.new("host-light", d)
        o.location = loc
        o.rotation_euler = (Vector((-5.25, -0.7, 0.8)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        scene.collection.objects.link(o)

    if MEJBA:
        box(-4.12, -2.33, 3.55, 0.94, "board", y=-2.6, d=0.06, r=0.10)
        box(-5.81, -2.33, 0.065, 0.75, "ember", y=-2.66, d=0.05, r=0.02)
        del visual_objects[-2:]
        text(HOST["name"], -5.64, -2.12, 0.27, align="LEFT", width=3.27, y=-2.7, visual=False, font="bold")
        text("AI Engineer & Software Engineer", -5.64, -2.53, 0.2, "clay", "LEFT", 3.27, y=-2.7, visual=False)
        text("https://www.mejba.me/", 6.64, -3.42, 0.19, "accent", "RIGHT", visual=False, space=1.02)
        return

    box(-4.30, -2.86, 3.3, 0.92, "slab", y=-2.6, d=0.06, r=0.10)
    box(-5.91, -2.86, 0.07, 0.92, "ember", y=-2.66, d=0.05, r=0.02)
    del visual_objects[-2:]
    text(HOST["name"], -5.70, -2.66, 0.25, align="LEFT", width=2.9, y=-2.7, visual=False, font="bold")
    text(HOST["role"], -5.70, -3.06, 0.19, "accent", "LEFT", 2.9, y=-2.7, visual=False)


def copy_block():
    if HOST:
        left, top, width, body_width, sizes = -2.24, 3.38, 8.8, 3.80, (0.235, 0.60, 0.325)
        title_h, floor = 1.25, BOARD_FLOOR
    else:
        left, top, width, body_width, sizes = -6.75, 2.75, 6.6, 6.5, (0.24, 0.68, 0.37)
        title_h, floor = 1.75, -3.4
    copy = {"align": "LEFT", "visual": False, "top": True}
    text(SCENE["kicker"], left, top, sizes[0], "accent", width=width, font="semibold", space=1.03, **copy)
    title_top = top - sizes[0] * CAP - 0.27
    title = text(
        SCENE["title"],
        left,
        title_top,
        sizes[1],
        width=width,
        max_h=title_h,
        lines=3,
        font="bold",
        leading=1.12,
        space=0.985,
        **copy,
    )
    bottom = title_top - height_of(title) - 0.30
    rule = box(left + 0.55, bottom, 1.1, 0.06, "ember", d=0.05, r=0.02)
    visual_objects.remove(rule)
    start = bottom - 0.36
    body = text(
        SCENE["body"],
        left,
        start,
        sizes[2],
        width=body_width,
        max_h=start - floor,
        lines=14,
        leading=1.38,
        **copy,
    )
    # The heading is there from the first frame, so a video never opens on an empty board.
    pop(rule, 0.1, 0.4)
    rest = body.location.copy()
    move(body, [(0.25, rest + Vector((-0.14, 0, 0))), (0.85, rest)])
    fade(body, 0.25, 0.45)
    return start


def camera():
    cam = bpy.data.cameras.new("camera")
    cam.lens = 36
    o = bpy.data.objects.new("camera", cam)
    o.rotation_euler = (math.pi / 2, 0, 0)
    scene.collection.objects.link(o)
    scene.camera = o
    # A slow push in. It stops early enough to keep the host and every word clear of the edges.
    move(o, [(0, (-0.10, -15.75, 0.03)), (FRAMES / FPS, (-0.02, -15.45, -0.03))])
    return o


def layout_report(cam):
    """Measure the finished layout so QA can catch clipped or colliding text."""
    scene.frame_set(FRAMES)
    bpy.context.view_layer.update()

    def bounds(o):
        pts = [world_to_camera_view(scene, cam, o.matrix_world @ Vector(c)) for c in o.bound_box]
        return [min(p.x for p in pts), min(p.y for p in pts), max(p.x for p in pts), max(p.y for p in pts)]

    texts = [
        {
            "text": o.data.body.replace("\n", " "),
            "box": bounds(o),
            "size": o["size"] * o.matrix_world.to_scale().x,
            "visual": o in visual_objects,
        }
        for o in text_objects
        if o.matrix_world.to_scale().x > 0.01  # A question mark that gave way to its answer is gone.
    ]
    solid = [bounds(o) for o in visual_objects]
    area = [
        min(b[0] for b in solid),
        min(b[1] for b in solid),
        max(b[2] for b in solid),
        max(b[3] for b in solid),
    ]
    return {"texts": texts, "visual_area": area}


def main():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    r = scene.render
    r.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = JOB["samples"]
    r.resolution_x, r.resolution_y, r.resolution_percentage = JOB["width"], JOB["height"], 100
    r.fps, scene.frame_start, scene.frame_end = FPS, 1, FRAMES
    r.image_settings.file_format, r.image_settings.quality = "JPEG", 97
    scene.view_settings.view_transform = "Standard"
    backdrop()
    ready()
    top = copy_block()
    visual = SCENE["visual"]
    {
        "network": network,
        "table": table,
        "clusters": clusters,
        "flow": flow,
        "bars": bars,
        "tokens": tokens,
        "denoise": denoise,
        "filter": filter_grid,
        "versus": versus,
        "nested": nested,
        "hub": hub,
        "tagged": tagged,
    }[visual["type"]](visual)
    even_sizes()
    if HOST:
        classroom(top)
    cam = camera()
    out = Path(JOB["out"])
    (out / "layout.json").write_text(json.dumps(layout_report(cam)))
    r.filepath = str(out / "f_")
    if JOB.get("stills"):
        for n in JOB["stills"]:
            scene.frame_set(n)
            r.filepath = str(out / f"still_{n:05}")
            bpy.ops.render.render(write_still=True)
    else:
        bpy.ops.render.render(animation=True)


main()
