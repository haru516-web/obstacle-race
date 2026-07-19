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
        "body", (0, 0.92, 0.035), (0.66, 0.74, 0.56), orange, model,
        pear=0.34, asymmetry=0.34, cheek_bulge=0.05, bottom_flatten=0.46,
    )
    sculpted_blob("neckBlend", (0, 1.32, -0.01), (0.53, 0.38, 0.46), orange, model, asymmetry=0.16, segments=32, rings=20)
    sculpted_blob("belly", (0.015, 0.88, -0.505), (0.39, 0.44, 0.125), cream, model, pear=0.18, asymmetry=0.22)
    sculpted_blob(
        "head", (0, 1.95, -0.02), (1.08, 0.87, 0.775), orange, model,
        boxiness=0.78, asymmetry=0.32, crown_dip=0.13, cheek_bulge=0.085, bottom_flatten=0.18,
        segments=48, rings=34,
    )

    left_ear = soft_cone("leftEar", (-0.70, 2.72, -0.015), 0.45, 0.86, (1.04, 1.0, 0.53), orange, model, tip_ratio=0.17)
    right_ear = soft_cone("rightEar", (0.70, 2.72, -0.015), 0.45, 0.86, (1.04, 1.0, 0.53), orange, model, tip_ratio=0.17)
    left_ear.rotation_euler[1] = -0.1
    right_ear.rotation_euler[1] = 0.1
    inner_l = soft_cone("innerL", (-0.70, 2.72, -0.26), 0.245, 0.53, (0.9, 1.0, 0.17), pink, model, tip_ratio=0.20)
    inner_r = soft_cone("innerR", (0.70, 2.72, -0.26), 0.245, 0.53, (0.9, 1.0, 0.17), pink, model, tip_ratio=0.20)

    sculpted_blob("maskL", (-0.255, 1.73, -0.815), (0.49, 0.275, 0.125), cream, model, pear=0.08, asymmetry=0.28, cheek_bulge=0.10)
    sculpted_blob("maskR", (0.255, 1.73, -0.815), (0.49, 0.275, 0.125), cream, model, pear=0.08, asymmetry=-0.23, cheek_bulge=0.10)
    sculpted_blob("muzzleBlend", (0, 1.62, -0.838), (0.25, 0.15, 0.09), cream, model, asymmetry=0.12, segments=28, rings=18)
    sculpted_blob("cheekL", (-0.605, 1.78, -0.90), (0.095, 0.061, 0.034), pink, model, asymmetry=0.25, segments=24, rings=16)
    sculpted_blob("cheekR", (0.605, 1.78, -0.90), (0.095, 0.061, 0.034), pink, model, asymmetry=-0.18, segments=24, rings=16)
    drop_l = uv_sphere("frustrationDropL", (-0.48, 1.99, -0.99), (0.038, 0.085, 0.025), blue, model, segments=20, rings=12)
    drop_r = uv_sphere("frustrationDropR", (0.48, 1.99, -0.99), (0.038, 0.085, 0.025), blue, model, segments=20, rings=12)
    drop_l.hide_render = drop_r.hide_render = True

    sculpted_blob("eyeL", (-0.305, 2.035, -0.91), (0.067, 0.105, 0.042), eye, model, asymmetry=0.12, segments=28, rings=18)
    sculpted_blob("eyeR", (0.305, 2.035, -0.91), (0.067, 0.105, 0.042), eye, model, asymmetry=-0.12, segments=28, rings=18)
    uv_sphere("eyeSparkL", (-0.328, 2.065, -0.944), (0.017, 0.023, 0.009), spark, model, segments=20, rings=12)
    uv_sphere("eyeSparkR", (0.292, 2.065, -0.944), (0.017, 0.023, 0.009), spark, model, segments=20, rings=12)
    uv_sphere("eyeSparkL2", (-0.29, 2.01, -0.944), (0.009, 0.011, 0.006), spark, model, segments=16, rings=10)
    uv_sphere("eyeSparkR2", (0.33, 2.01, -0.944), (0.009, 0.011, 0.006), spark, model, segments=16, rings=10)

    brow_l = rounded_cube("browL", (-0.32, 2.28, -0.91), (0.035, 0.095, 0.022), eye, model, bevel=0.45)
    brow_r = rounded_cube("browR", (0.32, 2.28, -0.91), (0.035, 0.095, 0.022), eye, model, bevel=0.45)
    brow_l.rotation_euler[1] = -0.50
    brow_r.rotation_euler[1] = 0.50
    nose = soft_cone("nose", (0, 1.79, -1.0), 0.074, 0.085, (1, 0.55, 1), eye, model, tip_ratio=0.08)
    nose.rotation_euler[0] = math.pi / 2
    curve("mouthL", [(0, 0, 0), (-0.047, -0.042, 0), (-0.105, 0.002, 0)], 0.018, eye, model, (-0.005, 1.69, -1.006))
    curve("mouthR", [(0, 0, 0), (0.047, -0.042, 0), (0.105, 0.002, 0)], 0.018, eye, model, (0.005, 1.69, -1.006))
    pout = curve("pout", [(-0.1, 0, 0), (0, 0.055, 0), (0.1, 0, 0)], 0.025, eye, model, (0, 1.64, -1.015))
    pout.hide_render = True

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

    sculpted_blob("armL", (-0.35, 1.07, -0.425), (0.145, 0.225, 0.112), orange, model, pear=0.22, asymmetry=0.26, segments=28, rings=18)
    sculpted_blob("armR", (0.35, 1.07, -0.425), (0.145, 0.225, 0.112), orange, model, pear=0.22, asymmetry=-0.21, segments=28, rings=18)
    sculpted_blob("pawPadL", (-0.35, 0.98, -0.535), (0.092, 0.062, 0.024), paw, model, asymmetry=0.18, segments=22, rings=14)
    sculpted_blob("pawPadR", (0.35, 0.98, -0.535), (0.092, 0.062, 0.024), paw, model, asymmetry=-0.18, segments=22, rings=14)
    for side, x in (("L", -0.35), ("R", 0.35)):
        for finger_index, offset in enumerate((-0.035, 0.035)):
            curve(f"finger{side}{finger_index}", [(0, 0, 0), (0.015, -0.04, 0)], 0.009, orange_dark, model, (x + offset, 1.01, -0.56))
    sculpted_blob("footL", (-0.27, 0.235, -0.035), (0.225, 0.115, 0.265), orange, model, asymmetry=0.28, bottom_flatten=0.55, segments=30, rings=20)
    sculpted_blob("footR", (0.27, 0.235, -0.035), (0.225, 0.115, 0.265), orange, model, asymmetry=-0.22, bottom_flatten=0.55, segments=30, rings=20)
    curve("toeL", [(-0.04, 0, 0), (0, -0.025, 0), (0.04, 0, 0)], 0.010, orange_dark, model, (-0.27, 0.22, -0.305))
    curve("toeR", [(-0.04, 0, 0), (0, -0.025, 0), (0.04, 0, 0)], 0.010, orange_dark, model, (0.27, 0.22, -0.305))

    tail_pivot = empty("tailPivot", model, (-0.56, 0.73, 0.25))
    curve("tail", [(0.0, 0.0, 0), (-0.36, 0.02, 0.06), (-0.55, 0.2, 0.11), (-0.42, 0.39, 0.08), (-0.18, 0.43, 0.03)], 0.105, orange, tail_pivot)
    curve("rumpLine", [(-0.11, 0, 0), (0, -0.05, 0), (0.11, 0, 0)], 0.022, orange_dark, model, (0, 0.67, 0.59))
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
    sculpted_blob("cheekL", (-0.56, 1.94, -0.875), (0.455, 0.405, 0.102), pink, model, pear=0.15, asymmetry=0.30, cheek_bulge=0.12, segments=38, rings=24)
    sculpted_blob("cheekR", (0.55, 1.94, -0.875), (0.455, 0.405, 0.102), pink, model, pear=0.15, asymmetry=-0.25, cheek_bulge=0.12, segments=38, rings=24)
    sculpted_blob("eyeL", (-0.13, 2.13, -1.015), (0.057, 0.032, 0.023), ink, model, asymmetry=0.10, segments=24, rings=16)
    sculpted_blob("eyeR", (0.13, 2.13, -1.015), (0.057, 0.032, 0.023), ink, model, asymmetry=-0.10, segments=24, rings=16)
    sculpted_blob("earL", (-0.67, 2.54, -0.015), (0.205, 0.285, 0.185), spot, model, pear=-0.20, asymmetry=0.28, segments=30, rings=20)
    ear_r = sculpted_blob("earR", (0.84, 2.31, -0.17), (0.37, 0.52, 0.16), white, model, pear=-0.32, asymmetry=-0.32, segments=38, rings=24)
    ear_r.rotation_euler[1] = -0.45
    ear_spot = irregular_patch("earRSpot", (0.86, 2.40, -0.31), (0.25, 0.35, 0.038), spot, model, seed=2.3, points=24)
    ear_spot.rotation_euler[1] = -0.45
    ear_inner = irregular_patch("earRInner", (0.87, 2.17, -0.33), (0.215, 0.30, 0.026), pink, model, seed=4.6, points=24)
    ear_inner.rotation_euler[1] = -0.45
    sculpted_blob("cowNose", (0, 2.03, -1.018), (0.044, 0.025, 0.020), ink, model, asymmetry=0.08, segments=20, rings=14)
    curve("cowMouth", [(-0.045, 0, 0), (0, -0.012, 0), (0.045, 0, 0)], 0.010, ink, model, (0, 1.985, -1.02))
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
    sculpted_blob("eyeL", (-0.27, 2.095, -0.805), (0.075, 0.025, 0.028), ink, model, asymmetry=0.12, segments=24, rings=14)
    sculpted_blob("eyeR", (0.27, 2.095, -0.805), (0.075, 0.025, 0.028), ink, model, asymmetry=-0.12, segments=24, rings=14)
    sculpted_blob("nose", (0, 1.93, -0.857), (0.095, 0.055, 0.038), ink, model, asymmetry=0.12, segments=26, rings=16)
    horn_l = soft_cone("hornL", (-0.43, 2.65, 0.02), 0.135, 0.38, (1, 1, 1), horn, model, tip_ratio=0.72)
    horn_r = soft_cone("hornR", (0.43, 2.65, 0.02), 0.135, 0.38, (1, 1, 1), horn, model, tip_ratio=0.72)
    horn_l.rotation_euler[1] = -0.10
    horn_r.rotation_euler[1] = 0.10
    horn_upper_l = soft_cone("hornUpperL", (-0.40, 2.86, 0.02), 0.105, 0.24, (1,1,1), horn, model, tip_ratio=0.42)
    horn_upper_r = soft_cone("hornUpperR", (0.40, 2.86, 0.02), 0.105, 0.24, (1,1,1), horn, model, tip_ratio=0.42)
    horn_upper_l.rotation_euler[1] = -0.19
    horn_upper_r.rotation_euler[1] = 0.19
    for side, x in (("L", -0.43), ("R", 0.43)):
        torus(f"hornBand{side}0", (x, 2.58, 0.02), 0.132, 0.018, (1,1,1), material("Mofujii Horn Bands", "#9a7d6a"), model)
        torus(f"hornBand{side}1", (x, 2.70, 0.02), 0.12, 0.016, (1,1,1), material("Mofujii Horn Bands", "#9a7d6a"), model)
        sculpted_blob(
            f"hornTip{side}",
            (x + (-0.035 if side == "L" else 0.035), 2.99, 0.02),
            (0.068, 0.058, 0.07), horn, model,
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


def add_building(root, key, width, height, depth, wall_color, roof_color, awning_color, style=0):
    wall = material(f"{key} Wall", wall_color)
    roof = material(f"{key} Roof", roof_color)
    frame = material(f"{key} Frame", "#fff0d5")
    glass = material(f"{key} Glass", "#b9dfe0", roughness=0.28)
    awning = material(f"{key} Awning", awning_color)
    dark = material(f"{key} Trim", "#65544a")
    rounded_cube(f"{key}_wall", (0, height / 2, 0), (width / 2, height / 2, depth / 2), wall, root, "wall", bevel=0.14)
    rounded_cube(f"{key}_plinth", (0, 0.22, 0), (width * 0.51, 0.22, depth * 0.51), dark, root, "trim", bevel=0.08)
    if style == 1:
        rounded_cube(f"{key}_roof", (0, height + 0.18, 0), (width * 0.55, 0.22, depth * 0.55), roof, root, "roof", bevel=0.18)
        rounded_cube(f"{key}_roofTop", (0, height + 0.48, 0.1), (width * 0.42, 0.2, depth * 0.45), roof, root, "roof", bevel=0.2)
    else:
        rounded_cube(f"{key}_roof", (0, height + 0.18, 0), (width * 0.55, 0.22, depth * 0.55), roof, root, "roof", bevel=0.16)
    cols = 3 if width > 4.4 else 2
    floors = max(2, int(height / 1.8))
    front_z = -depth / 2 - 0.05
    for floor in range(floors):
        y = 1.05 + floor * 1.55
        if y > height - 0.45:
            continue
        for col in range(cols):
            x = (col - (cols - 1) / 2) * width * 0.27
            rounded_cube(f"{key}_windowFrame_{floor}_{col}", (x, y, front_z), (0.42, 0.48, 0.08), frame, root, "frame", bevel=0.12)
            rounded_cube(f"{key}_window_{floor}_{col}", (x, y, front_z - 0.075), (0.33, 0.39, 0.035), glass, root, "glass", bevel=0.1)
            rounded_cube(f"{key}_sill_{floor}_{col}", (x, y - 0.48, front_z - 0.12), (0.48, 0.07, 0.12), dark, root, "trim", bevel=0.1)
    rounded_cube(f"{key}_door", (0, 0.75, front_z - 0.08), (0.52, 0.75, 0.08), dark, root, "trim", bevel=0.16)
    uv_sphere(f"{key}_doorKnob", (0.32, 0.77, front_z - 0.18), (0.055,0.055,0.04), awning, root, "awning", segments=16, rings=10)
    rounded_cube(f"{key}_awning", (0, 1.72, front_z - 0.38), (width * 0.44, 0.13, 0.43), frame, root, "frame", bevel=0.12)
    for index, x in enumerate((-0.75, -0.25, 0.25, 0.75)):
        rounded_cube(f"{key}_awningStripe_{index}", (x * width * 0.42, 1.72, front_z - 0.42), (width * 0.085, 0.14, 0.45), awning, root, "awning", bevel=0.08)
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
        ("building_goal", 5.6, 6.0, 4.5, "#e5b18b", "#9c6451", "#f1c265", 1),
    ]
    for key, width, height, depth, wall, roof, awning, style in specs:
        root = empty(key)
        root["asset"] = "town_building"
        add_building(root, key, width, height, depth, wall, roof, awning, style)
        merge_building_roles(root, key)
        roots.append(root)

    wood = material("Town Wood", PALETTE["wood"])
    leaf = material("Town Leaf", "#78a884")
    metal = material("Town Metal", "#555651", metallic=0.2)
    glow = material("Town Lamp Glow", "#ffe4a0", roughness=0.25)
    red = material("Festival Red", "#e76655")

    tree = empty("tree")
    cylinder("tree_trunk", (0, 0.85, 0), 0.16, 1.7, (1, 1, 1), wood, tree, "wood")
    uv_sphere("tree_crown", (0, 2.15, 0), (0.88, 1.12, 0.82), leaf, tree, "leaf", segments=24, rings=16)
    roots.append(tree)

    lamp = empty("lamp")
    cylinder("lamp_post", (0, 1.25, 0), 0.055, 2.5, (1, 1, 1), metal, lamp, "metal")
    uv_sphere("lamp_glow", (0, 2.55, 0), (0.24, 0.28, 0.24), glow, lamp, "glow", segments=20, rings=12)
    roots.append(lamp)

    bench = empty("bench")
    rounded_cube("bench_seat", (0, 0.58, 0), (0.72, 0.08, 0.24), wood, bench, "wood", bevel=0.12)
    rounded_cube("bench_back", (0, 0.92, 0.2), (0.72, 0.3, 0.07), wood, bench, "wood", bevel=0.12)
    for x in (-0.5, 0.5):
        rounded_cube(f"bench_leg_{x}", (x, 0.28, 0), (0.07, 0.28, 0.2), metal, bench, "metal", bevel=0.1)
    roots.append(bench)

    lantern = empty("lantern")
    cylinder("lantern_shell", (0, 0, 0), 0.22, 0.55, (1, 1, 1), red, lantern, "lantern", vertices=20)
    cylinder("lantern_light", (0, 0, -0.01), 0.14, 0.58, (1, 1, 1), glow, lantern, "glow", vertices=20)
    roots.append(lantern)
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
    for index, root in enumerate(roots[:4]):
        root.location.x = (index - 1.5) * 6.5
    for root in roots[4:]:
        root.location.x = (roots.index(root) - 5) * 2.3
        root.location.y = -4.5
    setup_preview(camera_location=(12.5, 17.0, 10.0), target=(0, 0, 3.0), ground_size=35)
    bpy.context.scene.render.resolution_x = 960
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
