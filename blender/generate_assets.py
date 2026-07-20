"""Generate the production GLB assets for Muu no Machi with Blender 5.x.

Run with:
  blender --background --python blender/generate_assets.py -- <project-root>

The script intentionally keeps every expressive facial part as a named object.
Three.js can therefore animate brows, cheeks, ears and eyes after GLB loading.
"""

from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector


PROJECT_ROOT = Path(sys.argv[sys.argv.index("--") + 1]).resolve() if "--" in sys.argv else Path.cwd()
MODEL_DIR = PROJECT_ROOT / "public" / "models"
SOURCE_DIR = PROJECT_ROOT / "blender" / "output"
PREVIEW_DIR = PROJECT_ROOT / "blender" / "previews"
for directory in (MODEL_DIR, SOURCE_DIR, PREVIEW_DIR):
    directory.mkdir(parents=True, exist_ok=True)


PALETTE = {
    "ink": "#49372f",
    "orange": "#f3a052",
    "orange_dark": "#e68e43",
    "cream": "#fff2d5",
    "paw": "#ffe3b9",
    "pink": "#f28d80",
    "pink_soft": "#f5aea0",
    "eye": "#3e2d28",
    "white": "#fffaf0",
    "cow_spot": "#54433d",
    "cow_belly": "#f7c96e",
    "goat": "#e9c8a7",
    "goat_light": "#fff0d5",
    "horn": "#796253",
    "wood": "#8f6448",
    "water": "#6bb7c8",
}


def hex_rgba(value: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    value = value.lstrip("#")
    srgb = tuple(int(value[i : i + 2], 16) / 255 for i in (0, 2, 4))
    linear = tuple(channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4 for channel in srgb)
    return linear + (alpha,)


def reset_scene() -> None:
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for datablocks in (bpy.data.meshes, bpy.data.curves, bpy.data.cameras, bpy.data.lights, bpy.data.materials):
        for block in list(datablocks):
            datablocks.remove(block)


def material(
    name: str,
    color: str,
    roughness: float = 0.78,
    metallic: float = 0.0,
    subsurface: float = 0.035,
    coat: float = 0.055,
    specular: float = 0.30,
) -> bpy.types.Material:
    existing = bpy.data.materials.get(name)
    if existing:
        return existing
    item = bpy.data.materials.new(name)
    item.diffuse_color = hex_rgba(color)
    item.use_nodes = True
    shader = item.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = hex_rgba(color)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    # A very light waxy/felt response keeps the characters from reading as
    # hard plastic.  The values are deliberately subtle so the GLB materials
    # remain attractive under Three.js' moving daylight as well as in Blender.
    for input_name in ("Subsurface Weight", "Subsurface"):
        if shader.inputs.get(input_name):
            shader.inputs[input_name].default_value = subsurface
            break
    for input_name in ("Coat Weight", "Clearcoat"):
        if shader.inputs.get(input_name):
            shader.inputs[input_name].default_value = coat
            break
    if shader.inputs.get("Coat Roughness"):
        shader.inputs["Coat Roughness"].default_value = 0.42
    if shader.inputs.get("Specular IOR Level"):
        shader.inputs["Specular IOR Level"].default_value = specular
    return item


def to_blender_location(value: tuple[float, float, float]) -> tuple[float, float, float]:
    # Three.js (x, y-up, z) -> Blender (x, -z, z-up).
    return value[0], -value[2], value[1]


def to_blender_scale(value: tuple[float, float, float]) -> tuple[float, float, float]:
    return value[0], value[2], value[1]


def finish_object(
    obj: bpy.types.Object,
    name: str,
    location: tuple[float, float, float],
    scale: tuple[float, float, float],
    item_material: bpy.types.Material,
    parent: bpy.types.Object | None,
    role: str | None = None,
) -> bpy.types.Object:
    obj.name = name
    if parent:
        obj.parent = parent
    obj.location = to_blender_location(location)
    obj.scale = to_blender_scale(scale)
    if obj.data and hasattr(obj.data, "materials"):
        obj.data.materials.append(item_material)
    if role:
        obj["role"] = role
    if obj.type == "MESH":
        for polygon in obj.data.polygons:
            polygon.use_smooth = True
    return obj


def empty(name: str, parent: bpy.types.Object | None = None, location=(0.0, 0.0, 0.0)) -> bpy.types.Object:
    obj = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(obj)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.2
    if parent:
        obj.parent = parent
    obj.location = to_blender_location(location)
    return obj


def uv_sphere(name, location, scale, item_material, parent=None, role=None, segments=32, rings=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings)
    return finish_object(bpy.context.object, name, location, scale, item_material, parent, role)


def sculpted_blob(
    name,
    location,
    scale,
    item_material,
    parent=None,
    role=None,
    segments=40,
    rings=28,
    pear=0.0,
    boxiness=0.0,
    asymmetry=0.0,
    crown_dip=0.0,
    cheek_bulge=0.0,
    bottom_flatten=0.0,
):
    """A hand-shaped superellipsoid used instead of untouched primitives.

    Local Blender Z is character-up and local Y is front/back.  The deformation
    is intentionally broad and low-frequency: it produces a sculpted silhouette
    without the noisy procedural lumps that make a small character look cheap.
    """
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings)
    obj = bpy.context.object
    for vertex in obj.data.vertices:
        x, y, z = vertex.co
        original_x, original_y, original_z = x, y, z
        if boxiness:
            exponent = 1.0 - 0.26 * boxiness
            x = math.copysign(abs(x) ** exponent, x)
            z = math.copysign(abs(z) ** exponent, z)
        if pear:
            lower_weight = max(0.0, min(1.0, (0.55 - z) / 1.55))
            upper_weight = max(0.0, min(1.0, (z + 0.15) / 1.15))
            x *= 1.0 + pear * (0.24 * lower_weight - 0.08 * upper_weight)
            y *= 1.0 + pear * (0.15 * lower_weight - 0.05 * upper_weight)
        if crown_dip and z > 0.5:
            center = max(0.0, 1.0 - abs(x) * 1.9)
            z -= crown_dip * center * ((z - 0.5) / 0.5) ** 1.35
        if cheek_bulge and original_y > 0.15 and original_z < 0.1:
            cheek_weight = max(0.0, 1.0 - ((original_z + 0.25) / 0.75) ** 2)
            y *= 1.0 + cheek_bulge * cheek_weight
        if bottom_flatten and z < -0.62:
            blend = min(1.0, (-z - 0.62) / 0.38)
            z = z * (1.0 - blend * bottom_flatten) + (-0.78) * blend * bottom_flatten
        if asymmetry:
            latitude = max(0.0, 1.0 - original_z * original_z)
            handmade = (
                math.sin(original_z * 3.7 + original_y * 1.8) * 0.38
                + math.sin(original_x * 4.9 - original_z * 1.4) * 0.22
            )
            x += asymmetry * 0.045 * latitude * (0.35 + handmade)
            y *= 1.0 + asymmetry * 0.022 * math.sin(original_x * 3.3 + original_z * 2.1)
        vertex.co = (x, y, z)
    obj.data.update()
    return finish_object(obj, name, location, scale, item_material, parent, role)


def soft_cone(name, location, radius, depth, scale, item_material, parent=None, tip_ratio=0.18):
    """Rounded, slightly truncated cone for ears/horns with no CG-sharp tip."""
    bpy.ops.mesh.primitive_cone_add(vertices=32, radius1=radius, radius2=radius * tip_ratio, depth=depth)
    obj = bpy.context.object
    bevel_modifier = obj.modifiers.new("Hand softened edge", "BEVEL")
    bevel_modifier.width = min(radius * 0.22, depth * 0.08)
    bevel_modifier.segments = 3
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=bevel_modifier.name)
    return finish_object(obj, name, location, scale, item_material, parent)


def irregular_patch(
    name,
    location,
    scale,
    item_material,
    parent=None,
    seed=0.0,
    points=28,
    wobble_strength=1.0,
):
    """A shallow, hand-cut organic patch that follows the illustrated markings."""
    radius_x, radius_y, depth = scale
    vertices = []
    for side_y in (-depth, depth):
        for index in range(points):
            angle = math.tau * index / points
            wobble = 1.0 + wobble_strength * (
                0.11 * math.sin(angle * 3 + seed) + 0.055 * math.sin(angle * 5 - seed * 0.7)
            )
            vertices.append((radius_x * math.cos(angle) * wobble, side_y, radius_y * math.sin(angle) * wobble))
    front_center = len(vertices)
    vertices.append((0.0, -depth, 0.0))
    back_center = len(vertices)
    vertices.append((0.0, depth, 0.0))
    faces = []
    for index in range(points):
        nxt = (index + 1) % points
        faces.append((front_center, nxt, index))
        faces.append((back_center, points + index, points + nxt))
        faces.append((index, nxt, points + nxt, points + index))
    mesh_data = bpy.data.meshes.new(f"{name} sculpt")
    mesh_data.from_pydata(vertices, [], faces)
    mesh_data.update()
    obj = bpy.data.objects.new(name, mesh_data)
    bpy.context.scene.collection.objects.link(obj)
    bevel_modifier = obj.modifiers.new("Soft patch edge", "BEVEL")
    bevel_modifier.width = min(depth * 0.8, min(radius_x, radius_y) * 0.08)
    bevel_modifier.segments = 3
    bevel_modifier.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=bevel_modifier.name)
    finished = finish_object(obj, name, location, (1, 1, 1), item_material, parent)
    # Preserve the softly bevelled rim while keeping the broad illustrated
    # marking itself planar; smoothing an n-gon creates a crystalline highlight.
    for polygon in finished.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    return finished


def rounded_cube(name, location, scale, item_material, parent=None, role=None, bevel=0.22):
    bpy.ops.mesh.primitive_cube_add(size=2)
    obj = bpy.context.object
    modifier = obj.modifiers.new("Soft bevel", "BEVEL")
    modifier.width = bevel
    modifier.segments = 4
    modifier.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    return finish_object(obj, name, location, scale, item_material, parent, role)


def cone(name, location, radius, depth, scale, item_material, parent=None, vertices=3):
    bpy.ops.mesh.primitive_cone_add(vertices=vertices, radius1=radius, radius2=0.0, depth=depth)
    return finish_object(bpy.context.object, name, location, scale, item_material, parent)


def cylinder(name, location, radius, depth, scale, item_material, parent=None, role=None, vertices=24):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth)
    return finish_object(bpy.context.object, name, location, scale, item_material, parent, role)


def torus(name, location, major_radius, minor_radius, scale, item_material, parent=None, role=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major_radius, minor_radius=minor_radius, major_segments=32, minor_segments=10)
    return finish_object(bpy.context.object, name, location, scale, item_material, parent, role)


def curve(name, points, bevel, item_material, parent=None, location=(0.0, 0.0, 0.0), role=None):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 16
    data.bevel_depth = bevel
    data.bevel_resolution = 3
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for bezier_point, point in zip(spline.bezier_points, points):
        bezier_point.co = to_blender_location(point)
        bezier_point.handle_left_type = "AUTO"
        bezier_point.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    if parent:
        obj.parent = parent
    obj.location = to_blender_location(location)
    data.materials.append(item_material)
    if role:
        obj["role"] = role
    return obj


def build_komugi() -> bpy.types.Object:
    orange = material("Komugi Orange", PALETTE["orange"], roughness=0.72, subsurface=0.055, coat=0.035)
    orange_dark = material("Komugi Stripes", PALETTE["orange_dark"], roughness=0.76, subsurface=0.035)
    cream = material("Komugi Cream", PALETTE["cream"], roughness=0.7, subsurface=0.065, coat=0.025)
    paw = material("Komugi Paw", PALETTE["paw"], roughness=0.68, subsurface=0.07)
    pink = material("Komugi Blush", PALETTE["pink"], roughness=0.66, subsurface=0.09, coat=0.025)
    eye = material("Komugi Ink", PALETTE["eye"], roughness=0.38, subsurface=0.0, coat=0.18)
    spark = material("Eye Spark", "#fffdf7", roughness=0.35)
    blue = material("Frustration Drop", "#9edce5", roughness=0.32)

    model = empty("model")
    model["asset"] = "komugi"
    sculpted_blob(
        "body", (0, 0.88, 0.035), (0.60, 0.68, 0.53), orange, model,
        pear=0.34, asymmetry=0.34, cheek_bulge=0.05, bottom_flatten=0.46,
    )
    sculpted_blob("neckBlend", (0, 1.28, -0.01), (0.48, 0.35, 0.43), orange, model, asymmetry=0.16, segments=32, rings=20)
    sculpted_blob("belly", (0.015, 0.84, -0.485), (0.35, 0.39, 0.12), cream, model, pear=0.18, asymmetry=0.22)
    sculpted_blob(
        "head", (0, 1.94, -0.02), (1.12, 0.89, 0.79), orange, model,
        boxiness=0.86, asymmetry=0.32, crown_dip=0.15, cheek_bulge=0.11, bottom_flatten=0.21,
        segments=48, rings=34,
    )

    left_ear = soft_cone("leftEar", (-0.70, 2.72, -0.015), 0.45, 0.86, (1.04, 1.0, 0.53), orange, model, tip_ratio=0.17)
    right_ear = soft_cone("rightEar", (0.70, 2.72, -0.015), 0.45, 0.86, (1.04, 1.0, 0.53), orange, model, tip_ratio=0.17)
    left_ear.rotation_euler[1] = -0.1
    right_ear.rotation_euler[1] = 0.1
    inner_l = soft_cone("innerL", (-0.70, 2.72, -0.26), 0.245, 0.53, (0.9, 1.0, 0.17), pink, model, tip_ratio=0.20)
    inner_r = soft_cone("innerR", (0.70, 2.72, -0.26), 0.245, 0.53, (0.9, 1.0, 0.17), pink, model, tip_ratio=0.20)

    sculpted_blob("maskL", (-0.265, 1.72, -0.825), (0.52, 0.31, 0.13), cream, model, pear=0.08, asymmetry=0.28, cheek_bulge=0.12)
    sculpted_blob("maskR", (0.265, 1.72, -0.825), (0.52, 0.31, 0.13), cream, model, pear=0.08, asymmetry=-0.23, cheek_bulge=0.12)
    sculpted_blob("muzzleBlend", (0, 1.59, -0.853), (0.28, 0.17, 0.095), cream, model, asymmetry=0.12, segments=28, rings=18)
    sculpted_blob("cheekL", (-0.635, 1.76, -0.92), (0.145, 0.082, 0.038), pink, model, asymmetry=0.25, segments=24, rings=16)
    sculpted_blob("cheekR", (0.635, 1.76, -0.92), (0.145, 0.082, 0.038), pink, model, asymmetry=-0.18, segments=24, rings=16)
    drop_l = uv_sphere("frustrationDropL", (-0.48, 1.99, -0.99), (0.038, 0.085, 0.025), blue, model, segments=20, rings=12)
    drop_r = uv_sphere("frustrationDropR", (0.48, 1.99, -0.99), (0.038, 0.085, 0.025), blue, model, segments=20, rings=12)
    drop_l.hide_render = drop_r.hide_render = True

    sculpted_blob("eyeL", (-0.305, 2.055, -0.93), (0.086, 0.132, 0.046), eye, model, asymmetry=0.12, segments=28, rings=18)
    sculpted_blob("eyeR", (0.305, 2.055, -0.93), (0.086, 0.132, 0.046), eye, model, asymmetry=-0.12, segments=28, rings=18)
    uv_sphere("eyeSparkL", (-0.336, 2.095, -0.969), (0.022, 0.029, 0.010), spark, model, segments=20, rings=12)
    uv_sphere("eyeSparkR", (0.288, 2.095, -0.969), (0.022, 0.029, 0.010), spark, model, segments=20, rings=12)
    uv_sphere("eyeSparkL2", (-0.282, 2.005, -0.968), (0.011, 0.014, 0.006), spark, model, segments=16, rings=10)
    uv_sphere("eyeSparkR2", (0.34, 2.005, -0.968), (0.011, 0.014, 0.006), spark, model, segments=16, rings=10)

    brow_l = rounded_cube("browL", (-0.32, 2.31, -0.935), (0.040, 0.118, 0.024), eye, model, bevel=0.45)
    brow_r = rounded_cube("browR", (0.32, 2.31, -0.935), (0.040, 0.118, 0.024), eye, model, bevel=0.45)
    brow_l.rotation_euler[1] = -0.50
    brow_r.rotation_euler[1] = 0.50
    nose = soft_cone("nose", (0, 1.79, -1.0), 0.074, 0.085, (1, 0.55, 1), eye, model, tip_ratio=0.08)
    nose.rotation_euler[0] = math.pi / 2
    curve("mouthL", [(0, 0, 0), (-0.047, -0.042, 0), (-0.105, 0.002, 0)], 0.018, eye, model, (-0.005, 1.69, -1.006))
    curve("mouthR", [(0, 0, 0), (0.047, -0.042, 0), (0.105, 0.002, 0)], 0.018, eye, model, (0.005, 1.69, -1.006))
    pout = curve("pout", [(-0.1, 0, 0), (0, 0.055, 0), (0.1, 0, 0)], 0.025, eye, model, (0, 1.64, -1.015))
    pout.hide_render = True

    # Whisker pores and gently uneven whiskers make the face read as a hand-
    # sculpted cat at close camera angles without competing with the expression.
    for side, x in (("L", -0.41), ("R", 0.41)):
        direction = -1 if side == "L" else 1
        for dot_index, (dx, dy) in enumerate(((0.0, 0.03), (0.055 * direction, 0.0), (0.018 * direction, -0.052))):
            uv_sphere(
                f"whiskerDot{side}{dot_index}", (x + dx, 1.71 + dy, -0.975),
                (0.013, 0.013, 0.008), eye, model, segments=12, rings=8,
            )
        for whisker_index, rise in enumerate((0.055, -0.01, -0.075)):
            start_x = x + direction * 0.09
            curve(
                f"whisker{side}{whisker_index}",
                [(0, 0, 0), (direction * 0.17, rise * 0.35, 0), (direction * 0.36, rise, 0)],
                0.009, eye, model, (start_x, 1.72 + rise * 0.15, -0.974),
            )

    for index, x in enumerate((-0.27, 0.0, 0.27)):
        height = 0.26 if index == 1 else 0.21
        drift = -0.015 if index == 0 else (0.012 if index == 2 else 0.0)
        curve(
            f"stripeFront{index}",
            [(drift, height * 0.52, 0), (0, 0.02, -0.008), (drift * -0.4, -height * 0.50, 0)],
            0.040 if index == 1 else 0.036,
            orange_dark,
            model,
            (x, 2.54, -0.858),
        )

    sculpted_blob("armL", (-0.32, 1.02, -0.405), (0.145, 0.225, 0.112), orange, model, pear=0.22, asymmetry=0.26, segments=28, rings=18)
    sculpted_blob("armR", (0.32, 1.02, -0.405), (0.145, 0.225, 0.112), orange, model, pear=0.22, asymmetry=-0.21, segments=28, rings=18)
    sculpted_blob("pawPadL", (-0.32, 0.93, -0.515), (0.092, 0.062, 0.024), paw, model, asymmetry=0.18, segments=22, rings=14)
    sculpted_blob("pawPadR", (0.32, 0.93, -0.515), (0.092, 0.062, 0.024), paw, model, asymmetry=-0.18, segments=22, rings=14)
    for side, x in (("L", -0.35), ("R", 0.35)):
        for finger_index, offset in enumerate((-0.035, 0.035)):
            curve(f"finger{side}{finger_index}", [(0, 0, 0), (0.015, -0.04, 0)], 0.009, orange_dark, model, (x + offset - (0.03 if side == "L" else -0.03), 0.96, -0.54))
    sculpted_blob("footL", (-0.27, 0.235, -0.035), (0.225, 0.115, 0.265), orange, model, asymmetry=0.28, bottom_flatten=0.55, segments=30, rings=20)
    sculpted_blob("footR", (0.27, 0.235, -0.035), (0.225, 0.115, 0.265), orange, model, asymmetry=-0.22, bottom_flatten=0.55, segments=30, rings=20)
    # The soles only become obvious when Komugi is lifted or gently thrown.
    # That hidden reward makes the new grab interaction feel authored from all
    # angles instead of exposing an unfinished underside.
    sculpted_blob("solePadL", (-0.27, 0.205, -0.305), (0.092, 0.052, 0.022), paw, model, asymmetry=0.18, segments=20, rings=12)
    sculpted_blob("solePadR", (0.27, 0.205, -0.305), (0.092, 0.052, 0.022), paw, model, asymmetry=-0.18, segments=20, rings=12)
    curve("toeL", [(-0.04, 0, 0), (0, -0.025, 0), (0.04, 0, 0)], 0.010, orange_dark, model, (-0.27, 0.22, -0.305))
    curve("toeR", [(-0.04, 0, 0), (0, -0.025, 0), (0.04, 0, 0)], 0.010, orange_dark, model, (0.27, 0.22, -0.305))

    tail_pivot = empty("tailPivot", model, (-0.56, 0.73, 0.25))
    curve("tail", [(0.0, 0.0, 0), (-0.36, 0.02, 0.06), (-0.55, 0.2, 0.11), (-0.42, 0.39, 0.08), (-0.18, 0.43, 0.03)], 0.105, orange, tail_pivot)
    curve("rumpLine", [(-0.11, 0, 0), (0, -0.05, 0), (0.11, 0, 0)], 0.022, orange_dark, model, (0, 0.67, 0.59))
    for index, x in enumerate((-0.26, 0.0, 0.26)):
        curve(
            f"stripeBack{index}", [(0, 0.11, 0), (0, 0, -0.01), (0, -0.11, 0)],
            0.034 if index == 1 else 0.030, orange_dark, model, (x, 2.38, 0.75),
        )
    return model


def build_cow() -> bpy.types.Object:
    white = material("Mochiushi Milk", "#fff9e9", roughness=0.7, subsurface=0.06, coat=0.03)
    spot = material("Mochiushi Spots", PALETTE["cow_spot"], roughness=0.75, subsurface=0.025)
    belly = material("Mochiushi Belly", PALETTE["cow_belly"], roughness=0.9, subsurface=0.0, coat=0.0, specular=0.0)
    pink = material("Mochiushi Cheeks", PALETTE["pink"], roughness=0.62, subsurface=0.095, coat=0.035)
    ink = material("Mochiushi Ink", PALETTE["eye"], roughness=0.38, subsurface=0.0, coat=0.16)
    hoof = material("Mochiushi Hoof Lines", "#7b6258", roughness=0.62, subsurface=0.015)

    model = empty("model")
    model["asset"] = "mochiushi"
    sculpted_blob(
        "body", (0, 1.17, 0.035), (1.19, 1.30, 0.95), white, model,
        pear=0.72, asymmetry=0.38, cheek_bulge=0.08, bottom_flatten=0.48,
        segments=52, rings=36,
    )
    sculpted_blob("head", (-0.015, 2.08, -0.045), (0.81, 0.68, 0.66), white, model, pear=0.16, boxiness=0.12, asymmetry=-0.25, cheek_bulge=0.10)
    sculpted_blob("headBlend", (0, 1.71, -0.06), (0.80, 0.58, 0.72), white, model, pear=0.38, asymmetry=0.14, segments=34, rings=22)
    # The belly is a shallow soft cushion, pushed just far enough forward to
    # avoid the white torso intersecting its centre under oblique cameras.
    sculpted_blob(
        "belly", (0, 1.01, -1.005), (0.84, 0.90, 0.085), belly, model,
        pear=0.34, asymmetry=0.18, bottom_flatten=0.22, segments=48, rings=32,
    )
    for patch_index, (name, loc, size, seed) in enumerate((
        ("spotShoulder", (-0.63, 2.34, -0.60), (0.25, 0.31, 0.024), 0.4),
        ("spotSide", (0.91, 1.19, -0.88), (0.35, 0.60, 0.024), 1.8),
        ("spotCrown", (-0.39, 2.48, -0.49), (0.24, 0.27, 0.023), 3.1),
        ("spotBackL", (-0.62, 1.25, 0.94), (0.43, 0.60, 0.022), 4.2),
        ("spotBackR", (0.73, 0.86, 0.91), (0.39, 0.57, 0.022), 5.4),
        ("spotBackSmall", (0.18, 1.48, 0.96), (0.23, 0.26, 0.020), 6.5),
    )):
        patch = irregular_patch(name, loc, size, spot, model, seed=seed, points=32)
        if name == "spotSide":
            patch.rotation_euler[2] = -0.18
    sculpted_blob("cheekL", (-0.57, 1.94, -0.89), (0.49, 0.43, 0.12), pink, model, pear=0.15, asymmetry=0.30, cheek_bulge=0.14, segments=38, rings=24)
    sculpted_blob("cheekR", (0.57, 1.94, -0.89), (0.49, 0.43, 0.12), pink, model, pear=0.15, asymmetry=-0.25, cheek_bulge=0.14, segments=38, rings=24)
    sculpted_blob("eyeL", (-0.14, 2.15, -1.035), (0.072, 0.061, 0.027), ink, model, asymmetry=0.10, segments=24, rings=16)
    sculpted_blob("eyeR", (0.14, 2.15, -1.035), (0.072, 0.061, 0.027), ink, model, asymmetry=-0.10, segments=24, rings=16)
    uv_sphere("cowEyeSparkL", (-0.16, 2.17, -1.058), (0.017, 0.021, 0.008), material("Mochiushi Eye Spark", "#fffdf7", roughness=0.34), model, segments=16, rings=10)
    uv_sphere("cowEyeSparkR", (0.12, 2.17, -1.058), (0.017, 0.021, 0.008), material("Mochiushi Eye Spark", "#fffdf7", roughness=0.34), model, segments=16, rings=10)
    brow_l = rounded_cube("browL", (-0.18, 2.31, -1.02), (0.025, 0.082, 0.018), ink, model, bevel=0.38)
    brow_r = rounded_cube("browR", (0.18, 2.31, -1.02), (0.025, 0.082, 0.018), ink, model, bevel=0.38)
    brow_l.rotation_euler[1] = -0.28
    brow_r.rotation_euler[1] = 0.28
    sculpted_blob("earL", (-0.67, 2.54, -0.015), (0.205, 0.285, 0.185), spot, model, pear=-0.20, asymmetry=0.28, segments=30, rings=20)
    ear_r = sculpted_blob("earR", (0.84, 2.31, -0.17), (0.37, 0.52, 0.16), white, model, pear=-0.32, asymmetry=-0.32, segments=38, rings=24)
    ear_r.rotation_euler[1] = -0.45
    ear_spot = irregular_patch("earRSpot", (0.86, 2.40, -0.31), (0.25, 0.35, 0.038), spot, model, seed=2.3, points=24)
    ear_spot.rotation_euler[1] = -0.45
    ear_inner = irregular_patch("earRInner", (0.87, 2.17, -0.33), (0.215, 0.30, 0.026), pink, model, seed=4.6, points=24)
    ear_inner.rotation_euler[1] = -0.45
    sculpted_blob("nose", (0, 2.015, -1.045), (0.052, 0.031, 0.023), ink, model, asymmetry=0.08, segments=20, rings=14)
    curve("mouthL", [(0,0,0),(-0.04,-0.03,0),(-0.085,0.004,0)], 0.012, ink, model, (-0.004,1.96,-1.047))
    curve("mouthR", [(0,0,0),(0.04,-0.03,0),(0.085,0.004,0)], 0.012, ink, model, (0.004,1.96,-1.047))
    pout = curve("pout", [(-0.105,0,0),(0,0.052,0),(0.105,0,0)], 0.020, ink, model, (0,1.92,-1.055))
    pout.hide_render = True
    sculpted_blob("armL", (-0.43, 1.64, -0.985), (0.16, 0.185, 0.07), white, model, pear=0.30, asymmetry=0.28, segments=28, rings=18)
    sculpted_blob("armR", (0.43, 1.64, -0.985), (0.16, 0.185, 0.07), white, model, pear=0.30, asymmetry=-0.22, segments=28, rings=18)
    for side, x in (("L", -0.43), ("R", 0.43)):
        curve(f"cowFinger{side}", [(-0.035,0,0),(0,-0.024,0),(0.035,0,0)], 0.009, hoof, model, (x, 1.60, -1.057))
    sculpted_blob("footL", (-0.70, 0.13, -0.66), (0.19, 0.070, 0.16), white, model, asymmetry=0.30, bottom_flatten=0.58, segments=28, rings=18)
    sculpted_blob("footR", (0.70, 0.13, -0.66), (0.19, 0.070, 0.16), white, model, asymmetry=-0.24, bottom_flatten=0.58, segments=28, rings=18)
    curve("hoofL", [(-0.035,0,0),(0,-0.020,0),(0.035,0,0)], 0.008, hoof, model, (-0.70,0.11,-0.825))
    curve("hoofR", [(-0.035,0,0),(0,-0.020,0),(0.035,0,0)], 0.008, hoof, model, (0.70,0.11,-0.825))
    tail_pivot = empty("tailPivot", model, (0.93, 0.75, 0.35))
    curve("tail", [(0, 0, 0), (0.25, 0.0, 0.06), (0.3, 0.18, 0.1)], 0.07, spot, tail_pivot)
    uv_sphere("tailTuft", (0.3, 0.2, 0.1), (0.17, 0.2, 0.16), spot, tail_pivot)
    return model


def build_goat() -> bpy.types.Object:
    goat = material("Mofujii Wool", PALETTE["goat"], roughness=0.82, subsurface=0.055, coat=0.02)
    light = material("Mofujii Beard", PALETTE["goat_light"], roughness=0.86, subsurface=0.065, coat=0.015)
    horn = material("Mofujii Horn", PALETTE["horn"], roughness=0.62, subsurface=0.02, coat=0.08)
    pink = material("Mofujii Ear", "#ef9a87", roughness=0.65, subsurface=0.09, coat=0.025)
    ink = material("Mofujii Ink", PALETTE["eye"], roughness=0.4, subsurface=0.0, coat=0.15)
    wood = material("Mofujii Cane", PALETTE["wood"], roughness=0.58, subsurface=0.0, coat=0.10)

    model = empty("model")
    model["asset"] = "mofujii"
    sculpted_blob(
        "body", (0, 1.10, 0.035), (1.29, 1.14, 0.93), goat, model,
        pear=0.58, asymmetry=0.42, cheek_bulge=0.05, bottom_flatten=0.5,
        segments=52, rings=36,
    )
    sculpted_blob("head", (-0.015, 2.03, -0.12), (0.91, 0.70, 0.71), goat, model, pear=0.16, boxiness=0.08, asymmetry=-0.28, cheek_bulge=0.11, segments=44, rings=30)
    sculpted_blob("headBlend", (0.0, 1.70, -0.035), (0.86, 0.60, 0.68), goat, model, pear=0.32, asymmetry=0.16, segments=34, rings=22)
    beard = empty("beard", model)
    beard_specs = ((-0.35, 1.71, 0.39), (0, 1.69, 0.43), (0.35, 1.71, 0.39), (-0.23, 1.39, 0.405), (0.23, 1.39, 0.405), (0.0, 1.105, 0.35))
    for index, (x, y, size) in enumerate(beard_specs):
        sculpted_blob(
            f"beardPuff{index}", (x, y, -0.89 - (0.008 if index % 2 else 0)),
            (size, size * (0.88 if index < 3 else 0.93), 0.12), light, beard,
            pear=0.16 + index * 0.025, asymmetry=(0.34 if index % 2 == 0 else -0.28),
            bottom_flatten=0.08, segments=34, rings=22,
        )
    for side, center in (("L", -0.32), ("R", 0.32)):
        for index, offset in enumerate((-0.13, 0.0, 0.13)):
            sculpted_blob(
                f"browPuff{side}{index}",
                (center + offset, 2.30 + (index % 2) * 0.025, -0.742),
                (0.145, 0.108, 0.078), light, model,
                asymmetry=(0.22 if side == "L" else -0.20) + index * 0.03,
                segments=26, rings=16,
            )
    sculpted_blob("eyeL", (-0.27, 2.095, -0.835), (0.084, 0.058, 0.031), ink, model, asymmetry=0.12, segments=24, rings=14)
    sculpted_blob("eyeR", (0.27, 2.095, -0.835), (0.084, 0.058, 0.031), ink, model, asymmetry=-0.12, segments=24, rings=14)
    uv_sphere("goatEyeSparkL", (-0.295,2.115,-0.861),(0.018,0.021,0.009),material("Mofujii Eye Spark","#fffdf7",roughness=0.34),model,segments=16,rings=10)
    uv_sphere("goatEyeSparkR", (0.245,2.115,-0.861),(0.018,0.021,0.009),material("Mofujii Eye Spark","#fffdf7",roughness=0.34),model,segments=16,rings=10)
    brow_l = rounded_cube("browL", (-0.30, 2.235, -0.842), (0.030, 0.10, 0.020), ink, model, bevel=0.42)
    brow_r = rounded_cube("browR", (0.30, 2.235, -0.842), (0.030, 0.10, 0.020), ink, model, bevel=0.42)
    brow_l.rotation_euler[1] = -0.35
    brow_r.rotation_euler[1] = 0.35
    sculpted_blob("nose", (0, 1.93, -0.857), (0.095, 0.055, 0.038), ink, model, asymmetry=0.12, segments=26, rings=16)
    curve("mouthL", [(0,0,0),(-0.05,-0.035,0),(-0.11,0.005,0)],0.014,ink,model,(-0.006,1.845,-0.872))
    curve("mouthR", [(0,0,0),(0.05,-0.035,0),(0.11,0.005,0)],0.014,ink,model,(0.006,1.845,-0.872))
    pout = curve("pout",[(-0.12,0,0),(0,0.065,0),(0.12,0,0)],0.022,ink,model,(0,1.80,-0.882))
    pout.hide_render = True
    for side, x in (("L",-0.31),("R",0.31)):
        direction = -1 if side == "L" else 1
        curve(
            f"wrinkle{side}", [(0,0,0),(direction*0.08,0.035,0),(direction*0.16,0.015,0)],
            0.010, horn, model, (x,2.43,-0.77),
        )
    horn_l = soft_cone("hornL", (-0.43, 2.65, 0.02), 0.135, 0.38, (1, 1, 1), horn, model, tip_ratio=0.72)
    horn_r = soft_cone("hornR", (0.43, 2.65, 0.02), 0.135, 0.38, (1, 1, 1), horn, model, tip_ratio=0.72)
    horn_l.rotation_euler[1] = -0.10
    horn_r.rotation_euler[1] = 0.10
    horn_upper_l = soft_cone("hornUpperL", (-0.40, 2.86, 0.02), 0.105, 0.24, (1,1,1), horn, model, tip_ratio=0.28)
    horn_upper_r = soft_cone("hornUpperR", (0.40, 2.86, 0.02), 0.105, 0.24, (1,1,1), horn, model, tip_ratio=0.28)
    horn_upper_l.rotation_euler[1] = 0.16
    horn_upper_r.rotation_euler[1] = -0.16
    for side, x in (("L", -0.43), ("R", 0.43)):
        torus(f"hornBand{side}0", (x, 2.58, 0.02), 0.132, 0.018, (1,1,1), material("Mofujii Horn Bands", "#9a7d6a"), model)
        torus(f"hornBand{side}1", (x, 2.70, 0.02), 0.12, 0.016, (1,1,1), material("Mofujii Horn Bands", "#9a7d6a"), model)
        sculpted_blob(
            f"hornTip{side}",
            (x + (0.025 if side == "L" else -0.025), 2.985, 0.02),
            (0.058, 0.052, 0.062), horn, model,
            pear=-0.20, asymmetry=(0.18 if side == "L" else -0.18), segments=24, rings=16,
        )
    ear_l = sculpted_blob("earL", (-0.88, 2.17, -0.055), (0.44, 0.215, 0.185), goat, model, pear=-0.30, asymmetry=0.35, segments=36, rings=24)
    ear_r = sculpted_blob("earR", (0.88, 2.17, -0.055), (0.44, 0.215, 0.185), goat, model, pear=-0.30, asymmetry=-0.30, segments=36, rings=24)
    ear_l.rotation_euler[1] = 0.28
    ear_r.rotation_euler[1] = -0.28
    irregular_patch("earInnerL", (-0.91, 2.16, -0.225), (0.29, 0.09, 0.032), pink, model, seed=1.4, points=18).rotation_euler[1] = 0.28
    irregular_patch("earInnerR", (0.91, 2.16, -0.225), (0.29, 0.09, 0.032), pink, model, seed=3.7, points=18).rotation_euler[1] = -0.28
    sculpted_blob("armL", (-0.86, 1.12, -0.58), (0.165, 0.44, 0.135), goat, model, pear=0.36, asymmetry=0.32, segments=30, rings=20)
    sculpted_blob("armR", (0.74, 1.44, -0.675), (0.185, 0.26, 0.145), goat, model, pear=0.26, asymmetry=-0.26, segments=30, rings=20)
    sculpted_blob("canePaw", (0.88, 1.45, -0.65), (0.19, 0.17, 0.15), goat, model, pear=0.12, asymmetry=-0.22, segments=28, rings=18)
    for index, offset in enumerate((-0.055, 0.0, 0.055)):
        sculpted_blob(f"caneFinger{index}", (0.91 + offset, 1.48, -0.755), (0.043,0.065,0.035), goat, model, asymmetry=(-0.18 + index * 0.16), segments=20, rings=12)
    sculpted_blob("footL", (-0.57, 0.13, -0.64), (0.22, 0.088, 0.18), goat, model, asymmetry=0.28, bottom_flatten=0.56, segments=28, rings=18)
    sculpted_blob("footR", (0.57, 0.13, -0.64), (0.22, 0.088, 0.18), goat, model, asymmetry=-0.24, bottom_flatten=0.56, segments=28, rings=18)
    cane = curve("cane", [(0, 0, 0), (0, 1.58, 0), (0.12, 1.78, 0), (0.3, 1.72, 0)], 0.055, wood, model, (0.92, 0.18, -0.48))
    cane["interactive"] = "cane"
    curve("goatRump", [(-0.12,0,0),(0,-0.05,0),(0.12,0,0)], 0.018, horn, model, (0,0.62,0.93))
    return model


def star_badge(name, location, outer_radius, inner_radius, depth, item_material, parent=None, role=None, points=5):
    """Small softly bevelled star used by the reward shop and town signs."""
    outline = []
    for index in range(points * 2):
        angle = math.pi / 2 + math.pi * index / points
        radius = outer_radius if index % 2 == 0 else inner_radius
        outline.append((math.cos(angle) * radius, math.sin(angle) * radius))
    vertices = []
    for side_y in (-depth, depth):
        vertices.extend((x, side_y, z) for x, z in outline)
    front_center = len(vertices)
    vertices.append((0, -depth, 0))
    back_center = len(vertices)
    vertices.append((0, depth, 0))
    faces = []
    count = len(outline)
    for index in range(count):
        nxt = (index + 1) % count
        faces.append((front_center, nxt, index))
        faces.append((back_center, count + index, count + nxt))
        faces.append((index, nxt, count + nxt, count + index))
    mesh_data = bpy.data.meshes.new(f"{name} sculpt")
    mesh_data.from_pydata(vertices, [], faces)
    mesh_data.update()
    obj = bpy.data.objects.new(name, mesh_data)
    bpy.context.scene.collection.objects.link(obj)
    bevel_modifier = obj.modifiers.new("Rounded badge edge", "BEVEL")
    bevel_modifier.width = min(depth * 0.8, outer_radius * 0.08)
    bevel_modifier.segments = 3
    bevel_modifier.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=bevel_modifier.name)
    return finish_object(obj, name, location, (1, 1, 1), item_material, parent, role)


def add_building(root, key, width, height, depth, wall_color, roof_color, awning_color, style=0):
    wall = material(f"{key} Wall", wall_color, roughness=0.86, subsurface=0.0, coat=0.01, specular=0.24)
    roof = material(f"{key} Roof", roof_color, roughness=0.72, subsurface=0.0, coat=0.035, specular=0.30)
    frame = material(f"{key} Frame", "#fff0d5", roughness=0.76, subsurface=0.015, coat=0.02, specular=0.24)
    glass = material(f"{key} Glass", "#b9dfe0", roughness=0.18, subsurface=0.0, coat=0.26, specular=0.62)
    awning = material(f"{key} Awning", awning_color, roughness=0.68, subsurface=0.025, coat=0.025, specular=0.28)
    dark = material(f"{key} Trim", "#65544a", roughness=0.62, subsurface=0.0, coat=0.045, specular=0.3)
    leaf = material(f"{key} Leaves", "#688f67", roughness=0.84, subsurface=0.035, coat=0.0, specular=0.2)
    flower = material(f"{key} Flowers", awning_color, roughness=0.7, subsurface=0.055, coat=0.015, specular=0.22)
    soil = material(f"{key} Soil", "#5b4435", roughness=0.94, subsurface=0.0, coat=0.0, specular=0.12)
    glow = material(f"{key} Warm Light", "#ffd998", roughness=0.22, subsurface=0.0, coat=0.12, specular=0.48)
    brass = material(f"{key} Brass", "#b7894c", roughness=0.38, metallic=0.36, subsurface=0.0, coat=0.1, specular=0.44)

    rounded_cube(f"{key}_wall", (0, height / 2, 0), (width / 2, height / 2, depth / 2), wall, root, "wall", bevel=0.14)
    rounded_cube(f"{key}_plinth", (0, 0.22, 0), (width * 0.51, 0.22, depth * 0.51), dark, root, "trim", bevel=0.08)
    rounded_cube(f"{key}_cornice", (0, height - 0.20, -0.01), (width * 0.505, 0.12, depth * 0.51), frame, root, "frame", bevel=0.1)
    for side in (-1, 1):
        rounded_cube(
            f"{key}_pilaster_{side}",
            (side * width * 0.455, height * 0.49, -depth * 0.505),
            (0.11, height * 0.43, 0.09), frame, root, "frame", bevel=0.1,
        )
    if style == 1:
        rounded_cube(f"{key}_roof", (0, height + 0.18, 0), (width * 0.55, 0.22, depth * 0.55), roof, root, "roof", bevel=0.18)
        rounded_cube(f"{key}_roofTop", (0, height + 0.48, 0.1), (width * 0.42, 0.2, depth * 0.45), roof, root, "roof", bevel=0.2)
        rounded_cube(f"{key}_roofCrown", (0, height + 0.70, 0.1), (width * 0.28, 0.08, depth * 0.3), frame, root, "frame", bevel=0.13)
    elif style == 2:
        # A softly hipped bakery roof breaks the repeated box silhouette while
        # retaining the picture-book softness of the rest of the district.
        hip = soft_cone(
            f"{key}_roof", (0, height + 0.47, 0), 1.0, 0.92,
            (width * 0.56, 1.0, depth * 0.56), roof, root, tip_ratio=0.54,
        )
        hip["role"] = "roof"
        rounded_cube(f"{key}_roofEave", (0, height + 0.04, 0), (width * 0.57, 0.11, depth * 0.57), frame, root, "frame", bevel=0.12)
        rounded_cube(f"{key}_dormer", (0, height + 0.48, -depth * 0.49), (0.48, 0.34, 0.16), wall, root, "wall", bevel=0.15)
        rounded_cube(f"{key}_dormerGlass", (0, height + 0.49, -depth * 0.66), (0.31, 0.20, 0.025), glass, root, "glass", bevel=0.10)
    elif style == 3:
        # A narrow cupola gives the bookshop/clock-house its own skyline.
        rounded_cube(f"{key}_roof", (0, height + 0.18, 0), (width * 0.55, 0.22, depth * 0.55), roof, root, "roof", bevel=0.18)
        rounded_cube(f"{key}_roofTop", (0, height + 0.46, 0), (width * 0.39, 0.17, depth * 0.42), roof, root, "roof", bevel=0.17)
        cylinder(f"{key}_cupola", (0, height + 1.02, 0), 0.52, 0.82, (1,1,1), wall, root, "wall", vertices=28)
        soft_cone(f"{key}_cupolaRoof", (0, height + 1.58, 0), 0.68, 0.52, (1,1,1), roof, root, tip_ratio=0.16)["role"] = "roof"
        for face_index, z in enumerate((-0.53, 0.53)):
            rounded_cube(f"{key}_cupolaGlass_{face_index}", (0, height + 1.05, z), (0.22, 0.24, 0.025), glass, root, "glass", bevel=0.11)
    else:
        rounded_cube(f"{key}_roof", (0, height + 0.18, 0), (width * 0.55, 0.22, depth * 0.55), roof, root, "roof", bevel=0.16)
        rounded_cube(f"{key}_parapet", (0, height + 0.42, 0.06), (width * 0.44, 0.12, depth * 0.46), roof, root, "roof", bevel=0.14)

    cols = 3 if width > 4.4 else 2
    floors = max(2, int(height / 1.8))
    front_z = -depth / 2 - 0.05

    # Ground floor reads as an actual shop, with a central door and deep
    # display windows instead of another repeated residential row.
    for side in (-1, 1):
        shop_x = side * width * 0.255
        rounded_cube(f"{key}_shopFrame_{side}", (shop_x, 0.86, front_z), (width * 0.185, 0.64, 0.09), frame, root, "frame", bevel=0.13)
        rounded_cube(f"{key}_shopGlass_{side}", (shop_x, 0.86, front_z - 0.078), (width * 0.15, 0.52, 0.035), glass, root, "glass", bevel=0.1)
        rounded_cube(f"{key}_displayShelf_{side}", (shop_x, 0.56, front_z - 0.12), (width * 0.145, 0.045, 0.09), dark, root, "trim", bevel=0.06)
        for jar_index, offset in enumerate((-0.12, 0.0, 0.12)):
            sculpted_blob(
                f"{key}_displayTreat_{side}_{jar_index}",
                (shop_x + offset * width * 0.32, 0.76 + (jar_index % 2) * 0.08, front_z - 0.17),
                (0.075, 0.11, 0.04), flower if jar_index != 1 else awning, root, "awning",
                asymmetry=0.12 * side, segments=18, rings=12,
            )

    for floor in range(1, floors):
        y = 1.05 + floor * 1.55
        if y > height - 0.45:
            continue
        for col in range(cols):
            x = (col - (cols - 1) / 2) * width * 0.27
            rounded_cube(f"{key}_windowFrame_{floor}_{col}", (x, y, front_z), (0.42, 0.48, 0.08), frame, root, "frame", bevel=0.12)
            rounded_cube(f"{key}_window_{floor}_{col}", (x, y, front_z - 0.075), (0.33, 0.39, 0.035), glass, root, "glass", bevel=0.1)
            rounded_cube(f"{key}_sill_{floor}_{col}", (x, y - 0.48, front_z - 0.12), (0.48, 0.07, 0.12), dark, root, "trim", bevel=0.1)
            if floor == 1 and (col + style) % 2 == 0:
                rounded_cube(f"{key}_flowerBox_{col}", (x, y - 0.42, front_z - 0.20), (0.34, 0.10, 0.13), awning, root, "awning", bevel=0.09)
                rounded_cube(f"{key}_flowerSoil_{col}", (x, y - 0.30, front_z - 0.20), (0.30, 0.035, 0.10), soil, root, "soil", bevel=0.04)
                for plant_index, px in enumerate((-0.20, 0.0, 0.20)):
                    sculpted_blob(
                        f"{key}_windowLeaf_{col}_{plant_index}",
                        (x + px, y - 0.18 + (plant_index % 2) * 0.06, front_z - 0.21),
                        (0.11, 0.18, 0.08), leaf, root, "leaf", pear=-0.3,
                        asymmetry=(-0.25 + plant_index * 0.18), segments=18, rings=12,
                    )
                    uv_sphere(
                        f"{key}_windowFlower_{col}_{plant_index}",
                        (x + px, y - 0.06 + (plant_index % 2) * 0.04, front_z - 0.27),
                        (0.065, 0.065, 0.035), flower, root, "flower", segments=16, rings=10,
                    )

    rounded_cube(f"{key}_door", (0, 0.75, front_z - 0.08), (0.52, 0.75, 0.08), dark, root, "trim", bevel=0.16)
    rounded_cube(f"{key}_doorInset", (0, 0.91, front_z - 0.17), (0.34, 0.42, 0.035), glass, root, "glass", bevel=0.12)
    rounded_cube(f"{key}_doorStep", (0, 0.10, front_z - 0.28), (0.68, 0.10, 0.30), frame, root, "frame", bevel=0.10)
    uv_sphere(f"{key}_doorKnob", (0.32, 0.77, front_z - 0.18), (0.055,0.055,0.04), awning, root, "awning", segments=16, rings=10)
    rounded_cube(f"{key}_doorMat", (0, 0.035, front_z - 0.62), (0.48, 0.035, 0.25), awning, root, "awning", bevel=0.18)
    rounded_cube(f"{key}_mailBox", (width * 0.405, 1.17, front_z - 0.18), (0.18, 0.25, 0.13), dark, root, "trim", bevel=0.12)
    rounded_cube(f"{key}_mailSlot", (width * 0.405, 1.22, front_z - 0.32), (0.11, 0.022, 0.025), brass, root, "metal", bevel=0.12)
    rounded_cube(f"{key}_awning", (0, 1.72, front_z - 0.38), (width * 0.44, 0.13, 0.43), frame, root, "frame", bevel=0.12)
    for index, x in enumerate((-0.75, -0.25, 0.25, 0.75)):
        rounded_cube(f"{key}_awningStripe_{index}", (x * width * 0.42, 1.72, front_z - 0.42), (width * 0.085, 0.14, 0.45), awning, root, "awning", bevel=0.08)
    for scallop_index in range(9):
        x = (scallop_index - 4) * width * 0.095
        uv_sphere(
            f"{key}_awningScallop_{scallop_index}",
            (x, 1.59, front_z - 0.77), (width * 0.052, 0.08, 0.055),
            awning if scallop_index % 2 else frame, root, "awning", segments=14, rings=8,
        )

    # Shop identity badge; silhouettes remain legible even without text.
    sign_y = 2.18
    rounded_cube(f"{key}_signFrame", (0, sign_y, front_z - 0.13), (0.72, 0.31, 0.09), frame, root, "frame", bevel=0.16)
    rounded_cube(f"{key}_signFace", (0, sign_y, front_z - 0.225), (0.61, 0.235, 0.035), awning, root, "sign", bevel=0.13)
    icon_z = front_z - 0.275
    if key == "building_goal":
        star_badge(f"{key}_rewardStar", (0, sign_y, icon_z), 0.19, 0.085, 0.025, glow, root, "glow")
    elif key == "building_a":
        sculpted_blob(f"{key}_pawPad", (0, sign_y - 0.045, icon_z), (0.13, 0.105, 0.025), dark, root, "sign", pear=0.2, segments=18, rings=12)
        for toe_index, (x, y) in enumerate(((-0.12, 0.09), (-0.04, 0.14), (0.05, 0.14), (0.13, 0.085))):
            uv_sphere(f"{key}_pawToe_{toe_index}", (x, sign_y + y, icon_z), (0.052, 0.06, 0.022), dark, root, "sign", segments=14, rings=8)
    elif key == "building_b":
        for bubble_index, (x, y, size) in enumerate(((-0.14, -0.02, 0.08), (0.0, 0.08, 0.11), (0.15, -0.04, 0.065))):
            uv_sphere(f"{key}_waterBubble_{bubble_index}", (x, sign_y + y, icon_z), (size, size, 0.022), glow, root, "glow", segments=16, rings=10)
    elif key == "building_d":
        # Croissant-like crescent for the bakery.
        crescent = torus(f"{key}_croissant", (0, sign_y, icon_z), 0.14, 0.045, (1,0.72,0.6), glow, root, "sign")
        crescent.rotation_euler[0] = math.pi / 2
        rounded_cube(f"{key}_croissantCut", (0, sign_y + 0.09, icon_z - 0.02), (0.08,0.06,0.025), awning, root, "sign", bevel=0.08)
    elif key == "building_e":
        # Open book badge for the small clock-house/bookshop.
        left_page = rounded_cube(f"{key}_bookL", (-0.12,sign_y,icon_z),(0.12,0.16,0.025),frame,root,"sign",bevel=0.10)
        right_page = rounded_cube(f"{key}_bookR", (0.12,sign_y,icon_z),(0.12,0.16,0.025),frame,root,"sign",bevel=0.10)
        left_page.rotation_euler[1] = -0.18
        right_page.rotation_euler[1] = 0.18
        rounded_cube(f"{key}_bookSpine", (0,sign_y-0.015,icon_z-0.026),(0.02,0.16,0.018),dark,root,"sign",bevel=0.06)
    else:
        uv_sphere(f"{key}_flowerCenter", (0, sign_y, icon_z), (0.07, 0.07, 0.022), glow, root, "glow", segments=16, rings=10)
        for petal_index in range(6):
            angle = math.tau * petal_index / 6
            sculpted_blob(
                f"{key}_flowerPetal_{petal_index}",
                (math.cos(angle) * 0.14, sign_y + math.sin(angle) * 0.14, icon_z),
                (0.055, 0.10, 0.022), frame, root, "sign", pear=-0.25,
                asymmetry=0.12, segments=16, rings=10,
            )

    # Warm facade lamp, guttering and structural details give the town a lived-in scale.
    lamp_x = -width * 0.39
    rounded_cube(f"{key}_lampBracket", (lamp_x, 2.13, front_z - 0.19), (0.035, 0.17, 0.16), dark, root, "trim", bevel=0.08)
    sculpted_blob(f"{key}_lampGlow", (lamp_x, 2.05, front_z - 0.40), (0.13, 0.16, 0.12), glow, root, "glow", pear=-0.18, segments=18, rings=12)
    gutter = cylinder(f"{key}_gutter", (0, height + 0.02, front_z - 0.12), 0.05, width * 0.92, (1, 1, 1), dark, root, "trim", vertices=16)
    gutter.rotation_euler[1] = math.pi / 2

    if style == 1 and height > 5.4:
        balcony_y = min(3.65, height - 1.35)
        rounded_cube(f"{key}_balconyFloor", (0, balcony_y - 0.28, front_z - 0.42), (width * 0.37, 0.09, 0.40), frame, root, "frame", bevel=0.10)
        rounded_cube(f"{key}_balconyRailTop", (0, balcony_y + 0.16, front_z - 0.75), (width * 0.37, 0.045, 0.045), dark, root, "trim", bevel=0.06)
        for rail_index in range(7):
            x = (rail_index - 3) * width * 0.105
            rounded_cube(f"{key}_balconyRail_{rail_index}", (x, balcony_y - 0.04, front_z - 0.75), (0.028, 0.22, 0.028), dark, root, "trim", bevel=0.08)

    # Permanent planters stay tucked against the facade, outside the walking lane.
    for planter_index, side in enumerate((-1, 1)):
        px = side * width * 0.405
        rounded_cube(f"{key}_planter_{planter_index}", (px, 0.30, front_z - 0.31), (0.27, 0.25, 0.23), awning, root, "awning", bevel=0.12)
        rounded_cube(f"{key}_planterSoil_{planter_index}", (px, 0.55, front_z - 0.31), (0.23, 0.035, 0.19), soil, root, "soil", bevel=0.05)
        for leaf_index, dx in enumerate((-0.13, 0.0, 0.13)):
            sculpted_blob(
                f"{key}_planterLeaf_{planter_index}_{leaf_index}",
                (px + dx, 0.74 + (leaf_index % 2) * 0.08, front_z - 0.31),
                (0.12, 0.24, 0.10), leaf, root, "leaf", pear=-0.38,
                asymmetry=side * (0.16 + leaf_index * 0.05), segments=18, rings=12,
            )
            uv_sphere(
                f"{key}_planterFlower_{planter_index}_{leaf_index}",
                (px + dx, 0.90 + (leaf_index % 2) * 0.07, front_z - 0.39),
                (0.065, 0.065, 0.035), flower, root, "flower", segments=14, rings=8,
            )

    if key == "building_goal":
        # The goal building doubles as a tiny reward counter: jars and a brass
        # bell provide an instantly readable payoff destination.
        rounded_cube(f"{key}_rewardCounter", (0, 0.68, front_z - 0.62), (width * 0.29, 0.12, 0.34), frame, root, "frame", bevel=0.12)
        rounded_cube(f"{key}_rewardFront", (0, 0.38, front_z - 0.48), (width * 0.27, 0.28, 0.14), awning, root, "awning", bevel=0.14)
        for reward_index, x in enumerate((-0.45, 0.0, 0.45)):
            sculpted_blob(
                f"{key}_rewardJar_{reward_index}", (x, 0.98, front_z - 0.69),
                (0.16, 0.23, 0.13), glass, root, "glass", pear=0.32,
                asymmetry=(-0.15 + reward_index * 0.13), segments=20, rings=14,
            )
            uv_sphere(
                f"{key}_rewardTreat_{reward_index}", (x, 0.98, front_z - 0.83),
                (0.085, 0.085, 0.045), flower if reward_index != 1 else glow,
                root, "glow", segments=14, rings=8,
            )
        uv_sphere(f"{key}_serviceBell", (0.68, 0.88, front_z - 0.74), (0.10, 0.07, 0.10), brass, root, "metal", segments=18, rings=12)
    elif key == "building_d":
        # Morning bread delivery: a crate and three uneven loaves explain why
        # this corner wakes earlier than the rest of town.
        crate_x = width * 0.31
        rounded_cube(f"{key}_breadCrate", (crate_x, 0.23, front_z - 0.57), (0.38, 0.22, 0.30), dark, root, "trim", bevel=0.10)
        for loaf_index, dx in enumerate((-0.19, 0.0, 0.19)):
            loaf = sculpted_blob(
                f"{key}_deliveryLoaf_{loaf_index}",
                (crate_x + dx, 0.53 + (loaf_index % 2) * 0.05, front_z - 0.60),
                (0.15, 0.11, 0.12), glow, root, "glow", pear=-0.18,
                asymmetry=(-0.16 + loaf_index * 0.15), segments=20, rings=14,
            )
            loaf.rotation_euler[2] = (-0.12 + loaf_index * 0.10)
    elif key == "building_e":
        # Returned books wait beside the door, a tiny daily-life cue that also
        # distinguishes the bookshop at street-level camera height.
        book_x = -width * 0.31
        for book_index, (book_y, book_width) in enumerate(((0.12, 0.31), (0.23, 0.27), (0.34, 0.34))):
            book = rounded_cube(
                f"{key}_returnBook_{book_index}",
                (book_x + (book_index - 1) * 0.035, book_y, front_z - 0.53),
                (book_width, 0.055, 0.22), awning if book_index != 1 else roof,
                root, "awning", bevel=0.08,
            )
            book.rotation_euler[2] = (book_index - 1) * 0.06

    for side in (-1, 1):
        side_x = side * (width / 2 + 0.055)
        for floor in range(min(3, floors)):
            y = 1.12 + floor * 1.55
            if y > height - 0.45:
                continue
            for side_index, z in enumerate((-depth * 0.2, depth * 0.2)):
                rounded_cube(f"{key}_sideFrame_{side}_{floor}_{side_index}", (side_x, y, z), (0.08, 0.42, 0.38), frame, root, "frame", bevel=0.1)
                rounded_cube(f"{key}_sideGlass_{side}_{floor}_{side_index}", (side_x + side * 0.07, y, z), (0.035, 0.33, 0.29), glass, root, "glass", bevel=0.08)
    back_z = depth / 2 + 0.055
    for back_x in (-width * 0.24, width * 0.24):
        rounded_cube(f"{key}_backFrame_{back_x}", (back_x, 1.25, back_z), (0.4, 0.48, 0.08), frame, root, "frame", bevel=0.1)
        rounded_cube(f"{key}_backGlass_{back_x}", (back_x, 1.25, back_z + 0.07), (0.31, 0.38, 0.035), glass, root, "glass", bevel=0.08)
    cylinder(f"{key}_downpipe", (width * 0.43, height * 0.48, front_z - 0.14), 0.045, height * 0.92, (1,1,1), dark, root, "trim", vertices=16)
    rounded_cube(f"{key}_chimney", (-width * 0.28, height + 0.72, depth * 0.12), (0.24, 0.54, 0.24), dark, root, "trim", bevel=0.09)
    rounded_cube(f"{key}_chimneyCap", (-width * 0.28, height + 1.25, depth * 0.12), (0.31, 0.08, 0.31), roof, root, "roof", bevel=0.10)
    root["base_width"] = width
    root["base_height"] = height
    root["base_depth"] = depth


def merge_building_roles(root: bpy.types.Object, key: str) -> None:
    role_groups: dict[str, list[bpy.types.Object]] = {}
    for child in list(root.children_recursive):
        if child.type == "MESH" and child.get("role"):
            role_groups.setdefault(child["role"], []).append(child)
    for role, objects in role_groups.items():
        if len(objects) < 2:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        for obj in objects:
            obj.select_set(True)
        bpy.context.view_layer.objects.active = objects[0]
        bpy.ops.object.join()
        merged = bpy.context.object
        merged.name = f"{key}_{role}"
        merged["role"] = role


def build_town_kit() -> list[bpy.types.Object]:
    roots = []
    specs = [
        ("building_a", 4.6, 5.5, 4.2, "#dca77d", "#8d6452", "#f0bd67", 0),
        ("building_b", 4.2, 6.4, 4.0, "#a9c8bc", "#638275", "#6db7c6", 1),
        ("building_c", 5.0, 4.9, 4.4, "#d8a4ad", "#825e69", "#ef765f", 0),
        ("building_d", 4.8, 5.3, 4.3, "#e6bd86", "#9b6754", "#e98a5f", 2),
        ("building_e", 4.3, 6.2, 4.1, "#a9b9d0", "#626e8b", "#d49384", 3),
        ("building_goal", 5.6, 6.0, 4.5, "#e5b18b", "#9c6451", "#f1c265", 1),
    ]
    for key, width, height, depth, wall, roof, awning, style in specs:
        root = empty(key)
        root["asset"] = "town_building"
        add_building(root, key, width, height, depth, wall, roof, awning, style)
        merge_building_roles(root, key)
        roots.append(root)

    wood = material("Town Wood", PALETTE["wood"], roughness=0.7, subsurface=0.0, coat=0.045, specular=0.3)
    wood_light = material("Town Light Wood", "#c99b69", roughness=0.68, subsurface=0.0, coat=0.035, specular=0.28)
    leaf = material("Town Leaf", "#78a884", roughness=0.84, subsurface=0.04, coat=0.0, specular=0.2)
    leaf_light = material("Town Leaf Light", "#a1c18b", roughness=0.82, subsurface=0.04, coat=0.0, specular=0.2)
    flower = material("Town Flowers", "#ef8778", roughness=0.68, subsurface=0.07, coat=0.015, specular=0.22)
    soil = material("Town Soil", "#574338", roughness=0.95, subsurface=0.0, coat=0.0, specular=0.1)
    ceramic = material("Town Ceramic", "#d89b75", roughness=0.56, subsurface=0.02, coat=0.12, specular=0.34)
    metal = material("Town Metal", "#555651", roughness=0.42, metallic=0.3, subsurface=0.0, coat=0.12, specular=0.44)
    brass = material("Town Brass", "#bd8b4d", roughness=0.36, metallic=0.42, subsurface=0.0, coat=0.14, specular=0.46)
    glow = material("Town Lamp Glow", "#ffe4a0", roughness=0.18, subsurface=0.0, coat=0.18, specular=0.58)
    red = material("Festival Red", "#e76655", roughness=0.62, subsurface=0.025, coat=0.035, specular=0.3)
    cream = material("Town Cream", "#fff0d4", roughness=0.73, subsurface=0.02, coat=0.02, specular=0.24)
    teal = material("Town Teal", "#6faeb0", roughness=0.66, subsurface=0.01, coat=0.05, specular=0.3)
    glass = material("Town Prop Glass", "#b6dfe0", roughness=0.16, subsurface=0.0, coat=0.3, specular=0.65)

    tree = empty("tree")
    tree["asset"] = "town_prop"
    cylinder("tree_trunk", (0, 0.90, 0), 0.18, 1.8, (1, 1, 1), wood, tree, "wood", vertices=20)
    for branch_index, (x, y, rotation) in enumerate(((-0.20, 1.52, -0.55), (0.22, 1.62, 0.58))):
        branch = cylinder(f"tree_branch_{branch_index}", (x, y, 0), 0.075, 0.68, (1,1,1), wood, tree, "wood", vertices=16)
        branch.rotation_euler[1] = rotation
    crown_specs = (
        (0.0, 2.32, 0.0, 0.76, 0.95, 0.72),
        (-0.52, 2.18, 0.02, 0.58, 0.70, 0.56),
        (0.52, 2.18, -0.02, 0.60, 0.72, 0.57),
        (-0.28, 2.68, 0.05, 0.53, 0.62, 0.50),
        (0.29, 2.66, -0.05, 0.55, 0.64, 0.52),
    )
    for crown_index, (x, y, z, sx, sy, sz) in enumerate(crown_specs):
        sculpted_blob(
            f"tree_crown_{crown_index}", (x, y, z), (sx, sy, sz),
            leaf if crown_index % 2 == 0 else leaf_light, tree, "leaf",
            pear=-0.12, asymmetry=(-0.28 + crown_index * 0.13), segments=24, rings=16,
        )
    for fruit_index, (x, y, z) in enumerate(((-0.42,2.42,-0.50),(0.18,2.63,-0.55),(0.48,2.28,-0.48))):
        uv_sphere(f"tree_blossom_{fruit_index}", (x,y,z), (0.09,0.09,0.06), flower, tree, "flower", segments=14, rings=8)
    merge_building_roles(tree, "tree")
    roots.append(tree)

    lamp = empty("lamp")
    lamp["asset"] = "town_prop"
    cylinder("lamp_post", (0, 1.25, 0), 0.055, 2.5, (1, 1, 1), metal, lamp, "metal")
    cylinder("lamp_base", (0, 0.16, 0), 0.19, 0.32, (1,1,1), metal, lamp, "metal", vertices=24)
    torus("lamp_baseRing", (0,0.33,0), 0.15, 0.025, (1,1,1), brass, lamp, "metal")
    crossbar = cylinder("lamp_crossbar", (0, 2.48, 0), 0.045, 0.62, (1,1,1), metal, lamp, "metal", vertices=18)
    crossbar.rotation_euler[1] = math.pi / 2
    for side in (-1,1):
        sculpted_blob(f"lamp_glow_{side}", (side * 0.24, 2.56, 0), (0.18,0.23,0.18), glow, lamp, "glow", pear=-0.18, segments=20, rings=12)
        rounded_cube(f"lamp_cap_{side}", (side * 0.24,2.79,0), (0.22,0.06,0.22), metal, lamp, "metal", bevel=0.12)
    star_badge("lamp_star", (0,2.22,-0.08), 0.11,0.05,0.025,brass,lamp,"metal")
    merge_building_roles(lamp, "lamp")
    roots.append(lamp)

    bench = empty("bench")
    bench["asset"] = "town_prop"
    for slat_index in range(4):
        rounded_cube(f"bench_seat_{slat_index}", (0, 0.54, (slat_index - 1.5) * 0.12), (0.76, 0.045, 0.045), wood_light if slat_index % 2 else wood, bench, "wood", bevel=0.10)
    for slat_index in range(4):
        rounded_cube(f"bench_back_{slat_index}", (0, 0.78 + slat_index * 0.15, 0.22), (0.76, 0.045, 0.045), wood_light if slat_index % 2 else wood, bench, "wood", bevel=0.10)
    for x in (-0.58, 0.58):
        rounded_cube(f"bench_leg_{x}", (x, 0.27, 0), (0.06, 0.28, 0.20), metal, bench, "metal", bevel=0.10)
        rounded_cube(f"bench_arm_{x}", (x, 0.68, -0.02), (0.055, 0.23, 0.28), metal, bench, "metal", bevel=0.11)
    star_badge("bench_badge", (0,0.99,-0.275),0.10,0.046,0.022,brass,bench,"metal")
    merge_building_roles(bench, "bench")
    roots.append(bench)

    lantern = empty("lantern")
    lantern["asset"] = "town_prop"
    cylinder("lantern_light", (0, 0, 0), 0.16, 0.54, (1, 1, 1), glow, lantern, "glow", vertices=24)
    for y in (-0.29, 0.29):
        torus(f"lantern_ring_{y}", (0,y,0),0.21,0.035,(1,1,1),red,lantern,"lantern")
    for rib_index in range(6):
        angle = math.tau * rib_index / 6
        rounded_cube(
            f"lantern_rib_{rib_index}",
            (math.cos(angle)*0.185,0,math.sin(angle)*0.185),
            (0.025,0.28,0.025), red, lantern, "lantern", bevel=0.07,
        )
    cylinder("lantern_tassel", (0,-0.48,0),0.025,0.34,(1,1,1),red,lantern,"lantern",vertices=12)
    merge_building_roles(lantern, "lantern")
    roots.append(lantern)

    planter = empty("planter")
    planter["asset"] = "town_prop"
    rounded_cube("planter_box", (0,0.24,0),(0.72,0.24,0.30),ceramic,planter,"pot",bevel=0.13)
    rounded_cube("planter_rim", (0,0.48,0),(0.78,0.07,0.34),cream,planter,"pot",bevel=0.10)
    rounded_cube("planter_soil", (0,0.54,0),(0.67,0.035,0.25),soil,planter,"soil",bevel=0.05)
    for plant_index, x in enumerate((-0.50,-0.25,0,0.25,0.50)):
        sculpted_blob(f"planter_leaf_{plant_index}",(x,0.76 + (plant_index%2)*0.10,0),(0.15,0.30,0.13),leaf if plant_index%2 else leaf_light,planter,"leaf",pear=-0.4,asymmetry=-0.25+plant_index*0.1,segments=18,rings=12)
        uv_sphere(f"planter_flower_{plant_index}",(x,1.0 + (plant_index%2)*0.08,-0.10),(0.085,0.085,0.05),flower,planter,"flower",segments=14,rings=8)
    merge_building_roles(planter, "planter")
    roots.append(planter)

    sign = empty("sign")
    sign["asset"] = "town_prop"
    for x in (-0.46,0.46):
        cylinder(f"sign_post_{x}",(x,0.68,0),0.05,1.36,(1,1,1),wood,sign,"wood",vertices=16)
    rounded_cube("sign_board",(0,1.18,0),(0.72,0.42,0.12),cream,sign,"sign",bevel=0.18)
    star_badge("sign_star",(0,1.18,-0.14),0.23,0.10,0.03,red,sign,"sign")
    rounded_cube("sign_arrow",(0,0.55,-0.08),(0.44,0.11,0.08),teal,sign,"sign",bevel=0.12)
    merge_building_roles(sign, "sign")
    roots.append(sign)

    reward_kiosk = empty("reward_kiosk")
    reward_kiosk["asset"] = "town_prop"
    rounded_cube("kiosk_base",(0,0.78,0),(1.12,0.78,0.70),cream,reward_kiosk,"wall",bevel=0.20)
    rounded_cube("kiosk_counter",(0,1.0,-0.76),(1.25,0.11,0.34),wood_light,reward_kiosk,"wood",bevel=0.13)
    rounded_cube("kiosk_roof",(0,2.06,0),(1.40,0.16,0.90),red,reward_kiosk,"awning",bevel=0.20)
    for stripe_index, x in enumerate((-0.9,-0.3,0.3,0.9)):
        rounded_cube(f"kiosk_roofStripe_{stripe_index}",(x*1.23,2.05,-0.08),(0.25,0.17,0.92),cream,reward_kiosk,"awning",bevel=0.12)
    for post_index, x in enumerate((-1.0,1.0)):
        rounded_cube(f"kiosk_post_{post_index}",(x,1.28,-0.25),(0.06,0.75,0.06),wood,reward_kiosk,"wood",bevel=0.09)
    for jar_index, x in enumerate((-0.56,0,0.56)):
        sculpted_blob(f"kiosk_jar_{jar_index}",(x,1.32,-0.82),(0.23,0.31,0.18),glass,reward_kiosk,"glass",pear=0.32,asymmetry=-0.14+jar_index*0.14,segments=20,rings=14)
        star_badge(f"kiosk_treat_{jar_index}",(x,1.32,-1.01),0.10,0.045,0.022,flower if jar_index!=1 else glow,reward_kiosk,"glow")
    rounded_cube("kiosk_sign",(0,2.48,-0.02),(0.66,0.26,0.10),teal,reward_kiosk,"sign",bevel=0.16)
    star_badge("kiosk_rewardStar",(0,2.48,-0.14),0.19,0.085,0.025,glow,reward_kiosk,"glow")
    merge_building_roles(reward_kiosk, "reward_kiosk")
    roots.append(reward_kiosk)

    picnic = empty("picnic")
    picnic["asset"] = "town_prop"
    cylinder("picnic_tableTop",(0,0.82,0),0.78,0.12,(1,1,1),wood_light,picnic,"wood",vertices=32)
    cylinder("picnic_tableLeg",(0,0.43,0),0.10,0.78,(1,1,1),metal,picnic,"metal",vertices=20)
    for seat_index, angle in enumerate((0,math.tau/3,math.tau*2/3)):
        x,z=math.cos(angle)*1.0,math.sin(angle)*1.0
        cylinder(f"picnic_stool_{seat_index}",(x,0.43,z),0.30,0.12,(1,1,1),wood,picnic,"wood",vertices=24)
        cylinder(f"picnic_stoolLeg_{seat_index}",(x,0.22,z),0.06,0.42,(1,1,1),metal,picnic,"metal",vertices=16)
    cylinder("picnic_umbrellaPole",(0,1.82,0),0.045,2.0,(1,1,1),metal,picnic,"metal",vertices=18)
    soft_cone("picnic_umbrella",(0,2.72,0),1.05,0.34,(1,1,1),red,picnic,tip_ratio=0.12)["role"]="awning"
    rounded_cube("picnic_basket",(0.38,1.02,0.06),(0.28,0.20,0.22),ceramic,picnic,"pot",bevel=0.14)
    star_badge("picnic_cookie",(-0.32,0.94,-0.20),0.13,0.09,0.035,glow,picnic,"glow",points=6)
    merge_building_roles(picnic, "picnic")
    roots.append(picnic)

    vending = empty("vending")
    vending["asset"] = "town_prop"
    rounded_cube("vending_body",(0,1.0,0),(0.62,1.0,0.42),teal,vending,"metal",bevel=0.18)
    rounded_cube("vending_glass",(-0.10,1.30,-0.44),(0.40,0.48,0.025),glass,vending,"glass",bevel=0.12)
    rounded_cube("vending_panel",(0.40,1.22,-0.45),(0.10,0.50,0.03),cream,vending,"frame",bevel=0.10)
    for row in range(3):
        for col in range(3):
            can_color = flower if (row + col) % 2 else glow
            cylinder(
                f"vending_can_{row}_{col}",(-0.34 + col*0.24,1.57-row*0.27,-0.49),
                0.065,0.13,(1,1,1),can_color,vending,"glow",vertices=14,
            )
    for button_index, y in enumerate((1.48,1.18,0.88)):
        uv_sphere(f"vending_button_{button_index}",(0.40,y,-0.50),(0.045,0.045,0.022),glow,vending,"glow",segments=14,rings=8)
    rounded_cube("vending_slot",(0.10,0.43,-0.47),(0.27,0.10,0.025),metal,vending,"metal",bevel=0.07)
    rounded_cube("vending_lightbox",(0,2.08,-0.06),(0.42,0.12,0.22),cream,vending,"frame",bevel=0.12)
    star_badge("vending_star",(0,2.08,-0.30),0.11,0.048,0.022,flower,vending,"glow")
    merge_building_roles(vending,"vending")
    roots.append(vending)

    bicycle = empty("bicycle")
    bicycle["asset"] = "town_prop"
    for wheel_index, x in enumerate((-0.58,0.58)):
        wheel = torus(f"bicycle_wheel_{wheel_index}",(x,0.47,0),0.38,0.035,(1,1,1),metal,bicycle,"metal")
        wheel.rotation_euler[0] = math.pi / 2
        for spoke_index in range(8):
            angle = math.tau * spoke_index / 8
            curve(
                f"bicycle_spoke_{wheel_index}_{spoke_index}",
                [(0,0,0),(math.cos(angle)*0.34,math.sin(angle)*0.34,0)],
                0.008,metal,bicycle,(x,0.47,-0.005),"metal",
            )
    frame_color = red
    curve("bicycle_frame_top",[(-0.42,0.52,0),(0,0.92,0),(0.36,0.52,0),(-0.42,0.52,0)],0.035,frame_color,bicycle,role="awning")
    curve("bicycle_fork",[(0.36,0.52,0),(0.50,1.12,0),(0.66,1.20,0)],0.025,metal,bicycle,role="metal")
    curve("bicycle_seat_post",[(0,0.92,0),(-0.10,1.18,0)],0.026,metal,bicycle,role="metal")
    rounded_cube("bicycle_seat",(-0.14,1.23,0),(0.19,0.045,0.09),wood,bicycle,"wood",bevel=0.10)
    merge_building_roles(bicycle,"bicycle")
    roots.append(bicycle)

    hydrant = empty("hydrant")
    hydrant["asset"] = "town_prop"
    cylinder("hydrant_body",(0,0.47,0),0.22,0.78,(1,1,1),red,hydrant,"metal",vertices=24)
    cylinder("hydrant_base",(0,0.12,0),0.34,0.18,(1,1,1),metal,hydrant,"metal",vertices=24)
    cylinder("hydrant_cap",(0,0.88,0),0.31,0.16,(1,1,1),red,hydrant,"metal",vertices=24)
    soft_cone("hydrant_dome",(0,1.02,0),0.27,0.24,(1,1,1),red,hydrant,tip_ratio=0.72)["role"]="metal"
    for side in (-1,1):
        sculpted_blob(f"hydrant_nozzle_{side}",(side*0.29,0.57,0),(0.16,0.15,0.15),metal,hydrant,"metal",segments=18,rings=12)
        uv_sphere(f"hydrant_bolt_{side}",(side*0.43,0.57,0),(0.055,0.055,0.055),brass,hydrant,"metal",segments=14,rings=8)
    merge_building_roles(hydrant,"hydrant")
    roots.append(hydrant)

    street_clock = empty("street_clock")
    street_clock["asset"] = "town_prop"
    cylinder("clock_post",(0,1.25,0),0.065,2.5,(1,1,1),metal,street_clock,"metal",vertices=20)
    cylinder("clock_base",(0,0.18,0),0.26,0.34,(1,1,1),metal,street_clock,"metal",vertices=24)
    clock_case = cylinder("clock_case",(0,2.68,0),0.48,0.18,(1,1,1),brass,street_clock,"metal",vertices=32)
    clock_case.rotation_euler[0] = math.pi / 2
    clock_face = cylinder("clock_face",(0,2.68,-0.12),0.40,0.035,(1,1,1),cream,street_clock,"frame",vertices=32)
    clock_face.rotation_euler[0] = math.pi / 2
    for tick_index in range(12):
        angle = math.tau * tick_index / 12
        rounded_cube(
            f"clock_tick_{tick_index}",(math.sin(angle)*0.31,2.68+math.cos(angle)*0.31,-0.145),
            (0.018,0.055 if tick_index%3==0 else 0.035,0.012),metal,
            street_clock,"metal",bevel=0.05,
        ).rotation_euler[1] = -angle
    curve("clock_hour",[(0,0,0),(-0.12,0.13,0)],0.022,metal,street_clock,(0,2.68,-0.17),"metal")
    curve("clock_minute",[(0,0,0),(0.05,0.23,0)],0.016,metal,street_clock,(0,2.68,-0.172),"metal")
    merge_building_roles(street_clock,"street_clock")
    roots.append(street_clock)

    bakery_cart = empty("bakery_cart")
    bakery_cart["asset"] = "town_prop"
    rounded_cube("cart_body",(0,0.72,0),(0.95,0.56,0.56),wood_light,bakery_cart,"wood",bevel=0.18)
    rounded_cube("cart_counter",(0,1.30,-0.15),(1.05,0.10,0.72),cream,bakery_cart,"frame",bevel=0.12)
    for wheel_index, x in enumerate((-0.72,0.72)):
        wheel = torus(f"cart_wheel_{wheel_index}",(x,0.35,0.48),0.34,0.055,(1,1,1),metal,bakery_cart,"metal")
        wheel.rotation_euler[0] = math.pi / 2
    for post_index, x in enumerate((-0.82,0.82)):
        rounded_cube(f"cart_post_{post_index}",(x,1.95,0),(0.05,0.72,0.05),wood,bakery_cart,"wood",bevel=0.08)
    rounded_cube("cart_canopy",(0,2.65,0),(1.20,0.13,0.78),red,bakery_cart,"awning",bevel=0.18)
    for stripe_index, x in enumerate((-0.8,-0.4,0,0.4,0.8)):
        rounded_cube(f"cart_stripe_{stripe_index}",(x,2.66,-0.02),(0.14,0.14,0.80),cream,bakery_cart,"awning",bevel=0.09)
    for treat_index, x in enumerate((-0.55,-0.18,0.18,0.55)):
        sculpted_blob(f"cart_treat_{treat_index}",(x,1.53,-0.38),(0.14,0.10,0.08),glow,bakery_cart,"glow",pear=-0.15,asymmetry=treat_index*.08,segments=18,rings=12)
    merge_building_roles(bakery_cart,"bakery_cart")
    roots.append(bakery_cart)
    return roots


def select_hierarchy(roots: list[bpy.types.Object]) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    for root in roots:
        root.select_set(True)
        for child in root.children_recursive:
            child.select_set(True)
    bpy.context.view_layer.objects.active = roots[0]


def export_glb(filename: str, roots: list[bpy.types.Object]) -> None:
    select_hierarchy(roots)
    bpy.ops.export_scene.gltf(
        filepath=str(MODEL_DIR / filename),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_extras=True,
        export_materials="EXPORT",
    )


def look_at(obj: bpy.types.Object, target: tuple[float, float, float]) -> None:
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def setup_preview(camera_location=(4.8, 8.6, 4.2), target=(0, 0, 1.35), ground_size=18.0) -> None:
    ground_mat = material("Preview Ground", "#f3e7d2")
    bpy.ops.mesh.primitive_plane_add(size=ground_size, location=(0, 0, 0))
    ground = bpy.context.object
    ground.name = "Preview Ground"
    ground.data.materials.append(ground_mat)

    bpy.ops.object.camera_add(location=camera_location)
    camera = bpy.context.object
    look_at(camera, target)
    camera.data.lens = 58
    bpy.context.scene.camera = camera

    bpy.ops.object.light_add(type="AREA", location=(4.0, 4.0, 7.0))
    key = bpy.context.object
    key.data.energy = 900
    key.data.shape = "DISK"
    key.data.size = 5.5
    look_at(key, target)
    bpy.ops.object.light_add(type="AREA", location=(-4.0, 2.0, 4.0))
    fill = bpy.context.object
    fill.data.energy = 520
    fill.data.size = 4.0
    look_at(fill, target)

    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 640
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.world.color = (0.82, 0.9, 0.89)
    scene.view_settings.look = "AgX - Medium High Contrast"


def save_and_render(name: str) -> None:
    bpy.context.scene.render.filepath = str(PREVIEW_DIR / f"{name}.png")
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(SOURCE_DIR / f"{name}.blend"))
    bpy.ops.render.render(write_still=True)


def generate_character(name: str, builder) -> None:
    reset_scene()
    root = builder()
    export_glb(f"{name}.glb", [root])
    setup_preview()
    save_and_render(name)


def generate_town() -> None:
    reset_scene()
    roots = build_town_kit()
    export_glb("town_kit.glb", roots)
    building_roots = [root for root in roots if root.get("asset") == "town_building"]
    prop_roots = [root for root in roots if root.get("asset") == "town_prop"]
    for root, x in zip(building_roots, (-14.5, -8.8, -3.0, 3.0, 8.8, 14.8)):
        root.location.x = x
        root.location.y = -1.7
    prop_layout = {
        "tree": (-9.3, 5.2, 0.0),
        "lamp": (-6.5, 5.1, 0.0),
        "bench": (-3.8, 5.2, 0.0),
        "lantern": (-1.4, 5.0, 2.6),
        "planter": (1.1, 5.2, 0.0),
        "sign": (3.7, 5.2, 0.0),
        "reward_kiosk": (6.8, 4.8, 0.0),
        "picnic": (10.5, 5.0, 0.0),
        "vending": (-12.4, 6.3, 0.0),
        "bicycle": (-9.0, 6.5, 0.0),
        "hydrant": (-6.3, 6.4, 0.0),
        "street_clock": (13.0, 6.3, 0.0),
        "bakery_cart": (16.5, 5.5, 0.0),
    }
    for root in prop_roots:
        x, y, z = prop_layout.get(root.name, (0.0, 5.0, 0.0))
        root.location = (x, y, z)
    setup_preview(camera_location=(20.0, 37.0, 18.0), target=(0.4, 0.8, 3.2), ground_size=68)
    bpy.context.scene.camera.data.lens = 56
    bpy.context.scene.render.resolution_x = 1600
    bpy.context.scene.render.resolution_y = 900
    save_and_render("town_kit")


REQUESTED_ASSETS = set(sys.argv[sys.argv.index("--") + 2 :]) if "--" in sys.argv else set()
if not REQUESTED_ASSETS or "komugi" in REQUESTED_ASSETS:
    generate_character("komugi", build_komugi)
if not REQUESTED_ASSETS or "mochiushi" in REQUESTED_ASSETS:
    generate_character("mochiushi", build_cow)
if not REQUESTED_ASSETS or "mofujii" in REQUESTED_ASSETS:
    generate_character("mofujii", build_goat)
if not REQUESTED_ASSETS or "town_kit" in REQUESTED_ASSETS:
    generate_town()
print(f"Generated Blender assets in {MODEL_DIR}")
