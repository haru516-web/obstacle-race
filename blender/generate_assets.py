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
TURNAROUND_DIR = PROJECT_ROOT / "blender" / "turnarounds"
for directory in (MODEL_DIR, SOURCE_DIR, PREVIEW_DIR, TURNAROUND_DIR):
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


def metaball_cloud(name, lobes, item_material, parent=None, resolution=0.045):
    """Create one watertight cloud mesh from overlapping ellipsoid lobes."""
    data = bpy.data.metaballs.new(f"{name} volume")
    data.resolution = resolution
    data.render_resolution = max(0.025, resolution * 0.72)
    data.threshold = 0.62
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    for location, scale in lobes:
        element = data.elements.new()
        element.type = "ELLIPSOID"
        element.co = to_blender_location(location)
        element.radius = 1.0
        element.size_x = scale[0]
        element.size_y = scale[2]
        element.size_z = scale[1]
        element.stiffness = 2.0
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.object
    obj.name = name
    if parent:
        obj.parent = parent
    obj.data.materials.append(item_material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def cloud_union_patch(name, lobes, center_z, depth, item_material, parent=None, samples=96):
    """Extrude the visible union envelope of overlapping 2D ellipses."""
    min_x = min(cx - rx for cx, cy, rx, ry in lobes)
    max_x = max(cx + rx for cx, cy, rx, ry in lobes)
    top = []
    bottom = []
    for index in range(samples + 1):
        x = min_x + (max_x - min_x) * index / samples
        upper_values = []
        lower_values = []
        for cx, cy, rx, ry in lobes:
            normalized = (x - cx) / max(rx, 1e-6)
            if abs(normalized) <= 1.0:
                height = ry * math.sqrt(max(0.0, 1.0 - normalized * normalized))
                upper_values.append(cy + height)
                lower_values.append(cy - height)
        if upper_values:
            top.append((x, max(upper_values)))
            bottom.append((x, min(lower_values)))
    outline = top + list(reversed(bottom))
    vertices = []
    for z in (center_z - depth, center_z + depth):
        vertices.extend(to_blender_location((x, y, z)) for x, y in outline)
    count = len(outline)
    faces = [tuple(range(count)), tuple(reversed(range(count, count * 2)))]
    for index in range(count):
        nxt = (index + 1) % count
        faces.append((index, nxt, count + nxt, count + index))
    mesh_data = bpy.data.meshes.new(f"{name} cloud envelope")
    mesh_data.from_pydata(vertices, [], faces)
    mesh_data.update()
    obj = bpy.data.objects.new(name, mesh_data)
    bpy.context.scene.collection.objects.link(obj)
    bevel_modifier = obj.modifiers.new("Cloud softened rim", "BEVEL")
    bevel_modifier.width = min(depth * 0.65, 0.045)
    bevel_modifier.segments = 4
    bevel_modifier.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=bevel_modifier.name)
    if parent:
        obj.parent = parent
    obj.data.materials.append(item_material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    return obj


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


def ellipsoid_surface_patch(
    name,
    center,
    half_size,
    radii,
    body_center_y,
    item_material,
    parent=None,
    surface="front",
    seed=0.0,
    points=36,
    rings=6,
    offset=0.006,
    pear=0.0,
    body_center_z=0.0,
):
    """Build a zero-thickness marking conforming to an ellipsoid.

    A flat marking card looks acceptable in its hero view but exposes a dark
    vertical edge from the other two turnaround cameras.  This mesh samples the
    host ellipsoid for every ring, so it remains attached in all three views and
    has no side wall that can become a floating rod.
    """
    rx, ry, rz = radii
    center_a, center_y = center
    size_a, size_y = half_size
    vertices = []

    def point_for(a, y):
        y_n = (y - body_center_y) / max(ry, 1e-6)
        lower_weight = max(0.0, min(1.0, (0.55 - y_n) / 1.55))
        upper_weight = max(0.0, min(1.0, (y_n + 0.15) / 1.15))
        effective_rx = rx * (1.0 + pear * (0.24 * lower_weight - 0.08 * upper_weight))
        effective_rz = rz * (1.0 + pear * (0.15 * lower_weight - 0.05 * upper_weight))
        if surface in ("front", "back"):
            x = a
            remaining = max(0.0025, 1.0 - (x / max(effective_rx, 1e-6)) ** 2 - y_n ** 2)
            z_sign = -1.0 if surface == "front" else 1.0
            z = body_center_z + z_sign * (effective_rz * math.sqrt(remaining) + offset)
        else:
            z = a
            remaining = max(0.0025, 1.0 - ((z - body_center_z) / max(effective_rz, 1e-6)) ** 2 - y_n ** 2)
            x_sign = -1.0 if surface == "left" else 1.0
            x = x_sign * (effective_rx * math.sqrt(remaining) + offset)
        return to_blender_location((x, y, z))

    vertices.append(point_for(center_a, center_y))
    for ring in range(1, rings + 1):
        radial = ring / rings
        for index in range(points):
            angle = math.tau * index / points
            boundary_weight = radial ** 2
            wobble = 1.0 + boundary_weight * (
                0.075 * math.sin(angle * 3 + seed)
                + 0.035 * math.sin(angle * 5 - seed * 0.71)
            )
            a = center_a + size_a * radial * math.cos(angle) * wobble
            y = center_y + size_y * radial * math.sin(angle) * wobble
            vertices.append(point_for(a, y))

    faces = []
    for index in range(points):
        faces.append((0, 1 + index, 1 + (index + 1) % points))
    for ring in range(1, rings):
        inner_start = 1 + (ring - 1) * points
        outer_start = 1 + ring * points
        for index in range(points):
            nxt = (index + 1) % points
            faces.append((inner_start + index, outer_start + index, outer_start + nxt, inner_start + nxt))
    if surface in ("front", "right"):
        faces = [tuple(reversed(face)) for face in faces]

    mesh_data = bpy.data.meshes.new(f"{name} conformal surface")
    mesh_data.from_pydata(vertices, [], faces)
    mesh_data.update()
    obj = bpy.data.objects.new(name, mesh_data)
    bpy.context.scene.collection.objects.link(obj)
    if parent:
        obj.parent = parent
    obj.data.materials.append(item_material)
    obj["role"] = "conformal_marking"
    obj["surface"] = surface
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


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


def tune_character_surface(
    item: bpy.types.Material,
    *,
    sheen: float = 0.08,
    sheen_roughness: float = 0.58,
    ior: float = 1.46,
) -> bpy.types.Material:
    """Give a character material a soft, production-friendly PBR response.

    The exported glTF keeps the conventional base-colour/roughness values,
    while Blender's master file retains the subtler fibre sheen for close-up
    art direction and future texture baking.
    """
    shader = item.node_tree.nodes.get("Principled BSDF") if item.use_nodes else None
    if not shader:
        return item
    for input_name in ("Sheen Weight", "Sheen"):
        if shader.inputs.get(input_name):
            shader.inputs[input_name].default_value = sheen
            break
    if shader.inputs.get("Sheen Roughness"):
        shader.inputs["Sheen Roughness"].default_value = sheen_roughness
    if shader.inputs.get("IOR"):
        shader.inputs["IOR"].default_value = ior
    return item


def rounded_triangle_patch(name, location, width, height, depth, item_material, parent=None, role=None):
    """A softly bevelled triangular prism for a readable cat nose."""
    points = ((-width * 0.5, height * 0.34), (width * 0.5, height * 0.34), (0.0, -height * 0.56))
    vertices = []
    for side_y in (-depth, depth):
        vertices.extend((x, side_y, z) for x, z in points)
    faces = [
        (0, 1, 2),
        (5, 4, 3),
        (0, 3, 4, 1),
        (1, 4, 5, 2),
        (2, 5, 3, 0),
    ]
    mesh_data = bpy.data.meshes.new(f"{name} sculpt")
    mesh_data.from_pydata(vertices, [], faces)
    mesh_data.update()
    obj = bpy.data.objects.new(name, mesh_data)
    bpy.context.scene.collection.objects.link(obj)
    bevel_modifier = obj.modifiers.new("Rounded nose edge", "BEVEL")
    bevel_modifier.width = min(width, height) * 0.16
    bevel_modifier.segments = 4
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=bevel_modifier.name)
    return finish_object(obj, name, location, (1, 1, 1), item_material, parent, role)


def build_komugi() -> bpy.types.Object:
    # Komugi is authored as a collection of animation-ready pieces, not a
    # monolithic blob.  Each face, ear, paw and marking can be art-directed or
    # replaced independently while preserving the names consumed by Three.js.
    orange = tune_character_surface(material(
        "Komugi Fur - Wheat Orange", "#f0a05c", roughness=0.58,
        subsurface=0.075, coat=0.035, specular=0.27,
    ), sheen=0.11, sheen_roughness=0.72)
    orange_light = tune_character_surface(material(
        "Komugi Fur - Sunlit Tips", "#f6b873", roughness=0.61,
        subsurface=0.07, coat=0.025, specular=0.25,
    ), sheen=0.12, sheen_roughness=0.76)
    orange_dark = tune_character_surface(material(
        "Komugi Fur - Cinnamon Markings", "#cf7638", roughness=0.64,
        subsurface=0.045, coat=0.025, specular=0.24,
    ), sheen=0.075, sheen_roughness=0.72)
    cream = tune_character_surface(material(
        "Komugi Fur - Vanilla Cream", "#fff0d1", roughness=0.6,
        subsurface=0.085, coat=0.025, specular=0.25,
    ), sheen=0.13, sheen_roughness=0.78)
    paw = tune_character_surface(material(
        "Komugi Paw Beans", "#eaa08f", roughness=0.53,
        subsurface=0.11, coat=0.055, specular=0.31,
    ), sheen=0.04, sheen_roughness=0.52)
    pink = tune_character_surface(material(
        "Komugi Blush", "#f29a91", roughness=0.62,
        subsurface=0.10, coat=0.018, specular=0.24,
    ), sheen=0.06, sheen_roughness=0.7)
    nose_mat = tune_character_surface(material(
        "Komugi Nose", "#b65f5a", roughness=0.42,
        subsurface=0.045, coat=0.12, specular=0.34,
    ), sheen=0.025, sheen_roughness=0.44)
    eye = tune_character_surface(material(
        "Komugi Eye - Cocoa Rim", "#3b2926", roughness=0.22,
        subsurface=0.0, coat=0.32, specular=0.48,
    ), sheen=0.0, ior=1.49)
    iris = tune_character_surface(material(
        "Komugi Eye - Amber Iris", "#b96535", roughness=0.2,
        subsurface=0.0, coat=0.34, specular=0.5,
    ), sheen=0.0, ior=1.49)
    pupil = tune_character_surface(material(
        "Komugi Eye - Deep Pupil", "#171416", roughness=0.16,
        subsurface=0.0, coat=0.38, specular=0.52,
    ), sheen=0.0, ior=1.5)
    spark = material("Komugi Eye - Catchlight", "#fffdf7", roughness=0.12, coat=0.42, specular=0.52)
    blue = material("Frustration Drop", "#9edce5", roughness=0.24, coat=0.28, specular=0.46)

    model = empty("model")
    model["asset"] = "komugi"
    model["design_version"] = "komugi-hero-2"
    model["design_notes"] = "layered stylized PBR cat; separated face, fur, ear and paw details"

    # Primary silhouette: a grounded pear body and a broad, gently asymmetrical
    # kitten head.  Overlaps deliberately hide hard seams under deformation.
    sculpted_blob(
        "body", (0, 0.91, 0.04), (0.66, 0.76, 0.57), orange, model,
        pear=0.48, boxiness=0.12, asymmetry=0.28,
        cheek_bulge=0.04, bottom_flatten=0.52, segments=48, rings=32,
    )
    sculpted_blob(
        "neckBlend", (0, 1.34, -0.005), (0.59, 0.38, 0.56), orange, model,
        pear=0.20, asymmetry=0.12, segments=38, rings=26,
    )
    torus("neckRuff", (0, 1.31, 0), 0.67, 0.105, (1.0, 0.78, 0.90), cream, model)
    sculpted_blob(
        "belly", (0.012, 0.86, -0.525), (0.38, 0.47, 0.105), cream, model,
        pear=0.28, asymmetry=0.15, cheek_bulge=0.05, segments=42, rings=28,
    )
    # One broad chest ruff sits partly behind the belly.  It creates a soft
    # scallop without reading as a row of beads at game distance.
    sculpted_blob(
        "chestRuff", (0, 1.20, -0.535), (0.31, 0.17, 0.065), cream, model,
        pear=-0.22, boxiness=0.10, asymmetry=0.08, segments=34, rings=22,
    )
    sculpted_blob(
        "head", (0, 1.96, -0.005), (1.06, 0.86, 0.77), orange, model,
        boxiness=0.72, asymmetry=0.24, crown_dip=0.115,
        cheek_bulge=0.15, bottom_flatten=0.24, segments=56, rings=38,
    )

    # Separate outer shells, inner leather, rim fluff and crown tufts keep the
    # ears readable when folded by the frustration animation.
    left_ear = soft_cone("leftEar", (-0.68, 2.68, -0.005), 0.43, 0.88, (1.02, 1.0, 0.58), orange, model, tip_ratio=0.15)
    right_ear = soft_cone("rightEar", (0.68, 2.68, -0.005), 0.43, 0.88, (1.02, 1.0, 0.58), orange, model, tip_ratio=0.15)
    left_ear.rotation_euler[1] = -0.09
    right_ear.rotation_euler[1] = 0.09
    inner_l = soft_cone("innerL", (-0.68, 2.67, -0.205), 0.275, 0.61, (0.88, 0.94, 0.13), pink, model, tip_ratio=0.18)
    inner_r = soft_cone("innerR", (0.68, 2.67, -0.205), 0.275, 0.61, (0.88, 0.94, 0.13), pink, model, tip_ratio=0.18)
    inner_l.rotation_euler[1] = -0.09
    inner_r.rotation_euler[1] = 0.09
    for side, x, lean in (("L", -0.68, -0.09), ("R", 0.68, 0.09)):
        ear_tip = soft_cone(
            f"earBackTip{side}", (x, 2.99, 0.015), 0.155, 0.245,
            (1.02, 1.0, 0.59), orange_dark, model, tip_ratio=0.14,
        )
        ear_tip.rotation_euler[1] = lean
    for index, (x, y, lean) in enumerate(((-0.105, 2.74, -0.10), (0.0, 2.78, 0.02), (0.105, 2.73, 0.11))):
        tuft = soft_cone(
            f"crownTuft{index}", (x, y, -0.005), 0.078, 0.235 if index == 1 else 0.20,
            (1.0, 1.0, 0.62), orange, model, tip_ratio=0.16,
        )
        tuft.rotation_euler[1] = lean

    # Layered muzzle and chin are independent deformation targets.
    sculpted_blob("maskL", (-0.255, 1.73, -0.785), (0.50, 0.30, 0.12), cream, model, pear=0.10, asymmetry=0.22, cheek_bulge=0.15, segments=42, rings=28)
    sculpted_blob("maskR", (0.255, 1.73, -0.785), (0.50, 0.30, 0.12), cream, model, pear=0.10, asymmetry=-0.19, cheek_bulge=0.15, segments=42, rings=28)
    sculpted_blob("muzzleBlend", (0, 1.61, -0.855), (0.285, 0.18, 0.075), cream, model, pear=0.14, asymmetry=0.08, segments=32, rings=22)
    sculpted_blob("chin", (0, 1.53, -0.82), (0.19, 0.105, 0.055), cream, model, pear=0.24, asymmetry=-0.06, segments=28, rings=18)
    sculpted_blob("cheekL", (-0.625, 1.77, -0.845), (0.16, 0.09, 0.028), pink, model, asymmetry=0.22, segments=28, rings=18)
    sculpted_blob("cheekR", (0.625, 1.77, -0.845), (0.16, 0.09, 0.028), pink, model, asymmetry=-0.18, segments=28, rings=18)
    drop_l = uv_sphere("frustrationDropL", (-0.48, 1.99, -0.99), (0.038, 0.085, 0.025), blue, model, segments=20, rings=12)
    drop_r = uv_sphere("frustrationDropR", (0.48, 1.99, -0.99), (0.038, 0.085, 0.025), blue, model, segments=20, rings=12)
    drop_l.hide_render = drop_r.hide_render = True

    # Eye roots are named animation groups.  Their layered children inherit
    # blinking and squash instead of leaving catchlights floating in mid-air.
    for side, x, asymmetry in (("L", -0.32, 0.10), ("R", 0.32, -0.10)):
        eye_root = empty(f"eye{side}", model, (x, 2.075, -0.798))
        sculpted_blob(
            f"eyeRim{side}", (0, 0, 0), (0.128, 0.174, 0.042), eye,
            eye_root, asymmetry=asymmetry, segments=34, rings=22,
        )
        sculpted_blob(
            f"eyeIris{side}", (0, -0.010, -0.047), (0.080, 0.116, 0.018), iris,
            eye_root, asymmetry=-asymmetry, segments=30, rings=20,
        )
        sculpted_blob(
            f"eyePupil{side}", (0, 0.002, -0.067), (0.041, 0.083, 0.010), pupil,
            eye_root, asymmetry=asymmetry, segments=26, rings=18,
        )
        highlight_x = -0.035 if side == "L" else -0.025
        uv_sphere(
            f"eyeSpark{side}", (highlight_x, 0.052, -0.082),
            (0.027, 0.035, 0.008), spark, eye_root, segments=20, rings=12,
        )
        uv_sphere(
            f"eyeSpark{side}2", (0.032, -0.052, -0.081),
            (0.012, 0.016, 0.006), spark, eye_root, segments=16, rings=10,
        )

    brow_l = curve("browL", [(-0.105, -0.012, 0), (0, 0.025, -0.003), (0.105, 0, 0)], 0.020, orange_dark, model, (-0.32, 2.35, -0.805))
    brow_r = curve("browR", [(-0.105, 0, 0), (0, 0.025, -0.003), (0.105, -0.012, 0)], 0.020, orange_dark, model, (0.32, 2.35, -0.805))
    brow_l.rotation_euler[1] = -0.08
    brow_r.rotation_euler[1] = 0.08
    rounded_triangle_patch("nose", (0, 1.79, -0.925), 0.145, 0.105, 0.026, nose_mat, model, "nose")
    sculpted_blob("noseGlint", (-0.026, 1.815, -0.955), (0.022, 0.013, 0.006), spark, model, segments=14, rings=8)
    curve("mouthL", [(0, 0, 0), (-0.045, -0.046, 0), (-0.112, -0.003, 0)], 0.015, eye, model, (-0.004, 1.70, -0.938))
    curve("mouthR", [(0, 0, 0), (0.045, -0.046, 0), (0.112, -0.003, 0)], 0.015, eye, model, (0.004, 1.70, -0.938))
    pout = curve("pout", [(-0.105, 0, 0), (0, 0.058, 0), (0.105, 0, 0)], 0.023, eye, model, (0, 1.64, -0.946))
    pout.hide_render = True

    # Whisker pores and gently uneven whiskers make the face read as a hand-
    # sculpted cat at close camera angles without competing with the expression.
    for side, x in (("L", -0.405), ("R", 0.405)):
        direction = -1 if side == "L" else 1
        for dot_index, (dx, dy) in enumerate(((0.0, 0.03), (0.055 * direction, 0.0), (0.018 * direction, -0.052))):
            uv_sphere(
                f"whiskerDot{side}{dot_index}", (x + dx, 1.72 + dy, -0.922),
                (0.011, 0.011, 0.006), eye, model, segments=12, rings=8,
            )
        for whisker_index, rise in enumerate((0.060, -0.006, -0.074)):
            start_x = x + direction * 0.09
            curve(
                f"whisker{side}{whisker_index}",
                [(0, 0, 0), (direction * 0.18, rise * 0.28, -0.005), (direction * 0.39, rise, 0.016)],
                0.0065, eye, model, (start_x, 1.73 + rise * 0.14, -0.918),
            )

    # Organic, shallow markings replace the former raised "stuck-on" rods.
    for index, x in enumerate((-0.245, 0.0, 0.245)):
        height = 0.155 if index == 1 else 0.13
        patch = irregular_patch(
            f"stripeFront{index}", (x, 2.54 + (0.025 if index == 1 else 0), -0.615),
            (0.052 if index == 1 else 0.045, height, 0.013), orange_dark,
            model, seed=1.8 + index * 1.9, points=22, wobble_strength=0.55,
        )
        patch.rotation_euler[1] = (-0.05 + index * 0.05)

    sculpted_blob("armL", (-0.45, 1.08, -0.43), (0.17, 0.27, 0.125), orange, model, pear=0.30, asymmetry=0.22, segments=34, rings=22)
    sculpted_blob("armR", (0.45, 1.08, -0.43), (0.17, 0.27, 0.125), orange, model, pear=0.30, asymmetry=-0.19, segments=34, rings=22)
    sculpted_blob("pawPadL", (-0.45, 0.95, -0.548), (0.098, 0.071, 0.022), paw, model, asymmetry=0.14, segments=24, rings=16)
    sculpted_blob("pawPadR", (0.45, 0.95, -0.548), (0.098, 0.071, 0.022), paw, model, asymmetry=-0.14, segments=24, rings=16)
    for side, x, direction in (("L", -0.45, -1), ("R", 0.45, 1)):
        for finger_index, offset in enumerate((-0.044, 0.0, 0.044)):
            curve(
                f"finger{side}{finger_index}", [(0, 0, 0), (direction * 0.006, -0.045, 0)],
                0.007, orange_dark, model, (x + offset, 0.985, -0.568),
            )
        sculpted_blob(
            f"wristTuft{side}", (x + direction * 0.08, 1.20, -0.44),
            (0.105, 0.07, 0.055), orange_light, model, pear=-0.25,
            asymmetry=direction * 0.2, segments=22, rings=14,
        )
    sculpted_blob("footL", (-0.30, 0.235, -0.035), (0.25, 0.13, 0.29), orange, model, asymmetry=0.24, bottom_flatten=0.66, segments=38, rings=24)
    sculpted_blob("footR", (0.30, 0.235, -0.035), (0.25, 0.13, 0.29), orange, model, asymmetry=-0.20, bottom_flatten=0.66, segments=38, rings=24)
    # The soles only become obvious when Komugi is lifted or gently thrown.
    # That hidden reward makes the new grab interaction feel authored from all
    # angles instead of exposing an unfinished underside.
    for side, x, direction in (("L", -0.30, -1), ("R", 0.30, 1)):
        sculpted_blob(
            f"solePad{side}", (x, 0.19, -0.318), (0.105, 0.060, 0.021),
            paw, model, asymmetry=direction * -0.16, segments=24, rings=16,
        )
        for bean_index, (dx, dy) in enumerate(((-0.072, 0.075), (0, 0.092), (0.072, 0.075))):
            sculpted_blob(
                f"toeBean{side}{bean_index}", (x + dx, 0.19 + dy, -0.316),
                (0.035, 0.028, 0.014), paw, model,
                asymmetry=direction * 0.12, segments=18, rings=12,
            )
        for toe_index, dx in enumerate((-0.078, 0, 0.078)):
            curve(
                f"toeLine{side}{toe_index}", [(0, 0.025, 0), (0, -0.025, 0)],
                0.0065, orange_dark, model, (x + dx, 0.31, -0.316),
            )

    tail_pivot = empty("tailPivot", model, (-0.56, 0.73, 0.25))
    tail_points = [(0.0, 0.0, 0), (-0.36, 0.02, 0.06), (-0.55, 0.2, 0.11), (-0.42, 0.39, 0.08), (-0.18, 0.43, 0.03)]
    curve("tail", tail_points, 0.115, orange, tail_pivot)
    curve("tailCinnamonBand", [(-0.50, 0.25, 0.10), (-0.47, 0.34, 0.095), (-0.40, 0.39, 0.08)], 0.118, orange_dark, tail_pivot)
    # A rounded puff avoids the flat cut of an overlaid curve segment when the
    # tail is viewed from behind during a throw.
    sculpted_blob(
        "tailCreamTip", (-0.18, 0.43, 0.03), (0.145, 0.14, 0.135), cream,
        tail_pivot, pear=-0.30, asymmetry=0.18, segments=28, rings=18,
    )
    curve("rumpLine", [(-0.11, 0, 0), (0, -0.05, 0), (0.11, 0, 0)], 0.022, orange_dark, model, (0, 0.67, 0.59))
    for index, x in enumerate((-0.26, 0.0, 0.26)):
        irregular_patch(
            f"stripeBack{index}", (x, 2.39, 0.735),
            (0.044 if index == 1 else 0.038, 0.13 if index == 1 else 0.11, 0.012),
            orange_dark, model, seed=6.3 + index * 1.4, points=20, wobble_strength=0.5,
        )
    for side, x in (("L", -0.33), ("R", 0.33)):
        irregular_patch(
            f"backHaunchMark{side}", (x, 1.04, 0.59), (0.11, 0.045, 0.012),
            orange_dark, model, seed=8.2 + (0.7 if side == "R" else 0),
            points=20, wobble_strength=0.58,
        )
    return model


def build_cow() -> bpy.types.Object:
    # Twelve shared PBR surfaces keep the art direction controlled and the GLB
    # economical.  Broad fur areas are matte with fibre sheen; only eyes,
    # keratin and the moist nose carry a tighter highlight.
    milk = tune_character_surface(material(
        "Mochiushi Fur - Warm Milk", "#fff8e8", roughness=0.79,
        subsurface=0.065, coat=0.018, specular=0.30,
    ), sheen=0.105, sheen_roughness=0.66)
    milk_shadow = tune_character_surface(material(
        "Mochiushi Fur - Milk Shadow", "#eadfcd", roughness=0.82,
        subsurface=0.055, coat=0.015, specular=0.28,
    ), sheen=0.09, sheen_roughness=0.68)
    spot = tune_character_surface(material(
        "Mochiushi Fur - Cocoa Spots", "#4c3b38", roughness=0.76,
        subsurface=0.035, coat=0.018, specular=0.30,
    ), sheen=0.085, sheen_roughness=0.64)
    strawberry = tune_character_surface(material(
        "Mochiushi Skin - Strawberry Blush", "#ef8e86", roughness=0.58,
        subsurface=0.105, coat=0.055, specular=0.34,
    ), sheen=0.04, sheen_roughness=0.53)
    belly_mat = tune_character_surface(material(
        "Mochiushi Fur - Strawberry Belly", "#f5aaa0", roughness=0.72,
        subsurface=0.08, coat=0.025, specular=0.29,
    ), sheen=0.085, sheen_roughness=0.61)
    horn_mat = tune_character_surface(material(
        "Mochiushi Horn - Oat Keratin", "#caae88", roughness=0.48,
        subsurface=0.018, coat=0.15, specular=0.39,
    ), sheen=0.015, sheen_roughness=0.44, ior=1.51)
    hoof_mat = tune_character_surface(material(
        "Mochiushi Hoof - Cocoa Keratin", "#70564d", roughness=0.50,
        subsurface=0.015, coat=0.13, specular=0.38,
    ), sheen=0.01, sheen_roughness=0.46, ior=1.51)
    eye_rim = tune_character_surface(material(
        "Mochiushi Eye - Cocoa Rim", "#392b2a", roughness=0.24,
        subsurface=0.0, coat=0.30, specular=0.48,
    ), sheen=0.0, ior=1.49)
    iris = tune_character_surface(material(
        "Mochiushi Eye - Honey Iris", "#b86e42", roughness=0.20,
        subsurface=0.0, coat=0.36, specular=0.52,
    ), sheen=0.0, ior=1.49)
    pupil = tune_character_surface(material(
        "Mochiushi Eye - Deep Pupil", "#161416", roughness=0.14,
        subsurface=0.0, coat=0.42, specular=0.54,
    ), sheen=0.0, ior=1.50)
    catchlight = material(
        "Mochiushi Eye - Catchlight", "#fffef8", roughness=0.10,
        subsurface=0.0, coat=0.46, specular=0.55,
    )
    nose_mat = tune_character_surface(material(
        "Mochiushi Nose - Berry Leather", "#a85455", roughness=0.35,
        subsurface=0.055, coat=0.18, specular=0.42,
    ), sheen=0.015, sheen_roughness=0.43, ior=1.47)

    def authored(obj, part: str, material_role: str) -> bpy.types.Object:
        obj["part"] = part
        obj["material_role"] = material_role
        return obj

    model = empty("model")
    model["asset"] = "mochiushi"
    model["design_version"] = "mochiushi-hero-2"
    model["design_notes"] = "eight-direction baby cow; layered face, hooves, horns, markings and tail"
    model["units"] = "meters"

    # Primary masses form one soft, throwable bean: a low barrel body, a
    # tucked neck bridge and a broad calf head.  The overlaps deliberately
    # hide hard seams during squash, grabbing and impact animation.
    authored(sculpted_blob(
        "body", (0, 0.99, 0.055), (0.90, 0.98, 0.69), milk, model,
        pear=0.58, boxiness=0.12, asymmetry=0.30, cheek_bulge=0.05,
        bottom_flatten=0.50, segments=54, rings=38,
    ), "primary_body", "soft_fur")
    authored(sculpted_blob(
        "headBlend", (0.0, 1.52, 0.015), (0.68, 0.43, 0.59), milk_shadow, model,
        pear=0.32, boxiness=0.08, asymmetry=0.12,
        bottom_flatten=0.12, segments=38, rings=26,
    ), "neck_transition", "soft_fur_shadow")
    authored(sculpted_blob(
        "head", (-0.012, 2.00, -0.025), (0.82, 0.70, 0.65), milk, model,
        pear=0.12, boxiness=0.24, asymmetry=-0.19, crown_dip=0.035,
        cheek_bulge=0.14, bottom_flatten=0.18, segments=56, rings=38,
    ), "primary_head", "soft_fur")
    authored(sculpted_blob(
        "belly", (0.008, 0.92, -0.665), (0.53, 0.57, 0.078), belly_mat, model,
        pear=0.34, boxiness=0.08, asymmetry=0.14,
        bottom_flatten=0.22, segments=44, rings=30,
    ), "strawberry_belly", "soft_fur_accent")

    # A layered muzzle gives the face an actual bridge, soft lips and nasal
    # volume instead of decals floating on the skull.
    authored(sculpted_blob(
        "muzzle", (0, 1.80, -0.610), (0.44, 0.29, 0.135), milk_shadow, model,
        pear=0.10, boxiness=0.18, asymmetry=0.08, cheek_bulge=0.10,
        segments=40, rings=26,
    ), "muzzle_cushion", "short_fur")
    authored(sculpted_blob(
        "snout", (0, 1.79, -0.730), (0.31, 0.18, 0.073), strawberry, model,
        pear=-0.08, boxiness=0.18, asymmetry=-0.06, segments=36, rings=24,
    ), "snout_leather", "soft_skin")
    authored(sculpted_blob(
        "nose", (0, 1.835, -0.804), (0.105, 0.066, 0.028), nose_mat, model,
        boxiness=0.18, asymmetry=0.10, segments=28, rings=18,
    ), "nose_plane", "moist_leather")
    for side, x in (("L", -0.095), ("R", 0.095)):
        authored(sculpted_blob(
            f"nostril{side}", (x, 1.825, -0.823), (0.030, 0.019, 0.009), pupil,
            model, asymmetry=0.12 if side == "L" else -0.12,
            segments=18, rings=10,
        ), "nostril", "eye_dark")
    authored(curve(
        "mouthL", [(0, 0, 0), (-0.055, -0.040, 0), (-0.128, -0.004, 0)],
        0.014, pupil, model, (-0.004, 1.705, -0.787), "eye_dark",
    ), "mouth_line", "eye_dark")
    authored(curve(
        "mouthR", [(0, 0, 0), (0.055, -0.040, 0), (0.128, -0.004, 0)],
        0.014, pupil, model, (0.004, 1.705, -0.787), "eye_dark",
    ), "mouth_line", "eye_dark")
    pout = authored(curve(
        "pout", [(-0.13, 0, 0), (0, 0.06, 0), (0.13, 0, 0)],
        0.022, pupil, model, (0, 1.675, -0.798), "eye_dark",
    ), "expression_pout", "eye_dark")
    pout.hide_render = True

    # The strawberry cheeks stay generous enough to squeeze, while a thinner
    # depth keeps the muzzle and eyes readable at close camera distances.
    for side, x, asymmetry in (("L", -0.485, 0.24), ("R", 0.485, -0.20)):
        authored(sculpted_blob(
            f"cheek{side}", (x, 1.88, -0.650), (0.225, 0.175, 0.070),
            strawberry, model, pear=0.08, asymmetry=asymmetry,
            cheek_bulge=0.12, segments=32, rings=20,
        ), "squeeze_cheek", "soft_skin")

    # Eyes are grouped so the existing blink/squash animation moves the rim,
    # iris, pupil and both catchlights as one anatomical unit.
    for side, x, asymmetry in (("L", -0.255, 0.10), ("R", 0.255, -0.10)):
        eye_root = empty(f"eye{side}", model, (x, 2.115, -0.640))
        eye_root["part"] = "eye_unit"
        authored(sculpted_blob(
            f"eyeRim{side}", (0, 0, 0), (0.112, 0.145, 0.040), eye_rim,
            eye_root, asymmetry=asymmetry, segments=34, rings=22,
        ), "eye_rim", "glossy_eye")
        authored(sculpted_blob(
            f"eyeIris{side}", (0, -0.004, -0.043), (0.073, 0.099, 0.017), iris,
            eye_root, asymmetry=-asymmetry, segments=30, rings=20,
        ), "iris", "glossy_eye")
        authored(sculpted_blob(
            f"eyePupil{side}", (0, 0.002, -0.061), (0.038, 0.068, 0.010), pupil,
            eye_root, asymmetry=asymmetry, segments=26, rings=18,
        ), "pupil", "glossy_eye")
        authored(uv_sphere(
            f"eyeSpark{side}", (-0.034, 0.047, -0.074), (0.024, 0.030, 0.007),
            catchlight, eye_root, segments=18, rings=10,
        ), "catchlight_primary", "catchlight")
        authored(uv_sphere(
            f"eyeSpark{side}2", (0.032, -0.045, -0.073), (0.010, 0.014, 0.005),
            catchlight, eye_root, segments=14, rings=8,
        ), "catchlight_secondary", "catchlight")
    authored(curve(
        "browL", [(-0.10, -0.008, 0), (0, 0.025, -0.003), (0.10, 0, 0)],
        0.018, spot, model, (-0.255, 2.345, -0.636), "soft_fur_spot",
    ), "brow", "soft_fur_spot")
    authored(curve(
        "browR", [(-0.10, 0, 0), (0, 0.025, -0.003), (0.10, -0.008, 0)],
        0.018, spot, model, (0.255, 2.345, -0.636), "soft_fur_spot",
    ), "brow", "soft_fur_spot")

    # Broad drooping ears plus short horns are the species read from every
    # angle.  The inner-ear plates are children, so frustration ear flicks do
    # not leave the coloured leather behind.
    for side, x, lean, asymmetry in (
        ("L", -0.790, -0.27, 0.22),
        ("R", 0.790, 0.25, -0.20),
    ):
        ear = authored(sculpted_blob(
            f"ear{side}", (x, 2.30, 0.010), (0.39, 0.205, 0.165),
            spot if side == "L" else milk, model, pear=-0.28,
            boxiness=0.10, asymmetry=asymmetry, segments=38, rings=24,
        ), "outer_ear", "soft_fur_spot" if side == "L" else "soft_fur")
        ear.rotation_euler[1] = lean
        authored(irregular_patch(
            f"earInner{side}", (0, 0, -0.83), (0.72, 0.62, 0.035),
            strawberry, ear, seed=2.6 if side == "L" else 4.1,
            points=24, wobble_strength=0.46,
        ), "inner_ear", "soft_skin")
    for side, x, lean in (("L", -0.43, -0.17), ("R", 0.43, 0.16)):
        horn = authored(soft_cone(
            f"horn{side}", (x, 2.56, 0.015), 0.145, 0.47,
            (0.90, 1.0, 0.78), horn_mat, model, tip_ratio=0.28,
        ), "horn", "keratin")
        horn.rotation_euler[1] = lean
        authored(torus(
            f"hornRing{side}", (x, 2.405, 0.015), 0.128, 0.025,
            (0.90, 1.0, 0.78), hoof_mat, model,
        ), "horn_base_ring", "keratin")

    # Irregular markings wrap all four readable quadrants instead of serving
    # only as frontal decals.  Side plates rotate into the YZ tangent plane.
    front_markings = (
        ("spotForehead", (-0.36, 2.27, -0.646), (0.235, 0.235, 0.020), 0.7),
        ("spotChest", (-0.47, 1.25, -0.676), (0.255, 0.340, 0.022), 1.9),
    )
    for name, location, scale, seed in front_markings:
        authored(irregular_patch(
            name, location, scale, spot, model, seed=seed, points=30,
            wobble_strength=0.70,
        ), "coat_marking", "soft_fur_spot")
    for name, location, scale, seed, angle in (
        ("spotSideL", (-0.874, 1.10, 0.08), (0.31, 0.43, 0.022), 3.2, math.pi / 2),
        ("spotSideR", (0.874, 1.36, -0.02), (0.27, 0.36, 0.022), 4.4, math.pi / 2),
        ("spotHaunchR", (0.845, 0.62, 0.22), (0.24, 0.29, 0.020), 5.5, math.pi / 2),
    ):
        marking = authored(irregular_patch(
            name, location, scale, spot, model, seed=seed, points=30,
            wobble_strength=0.72,
        ), "coat_marking", "soft_fur_spot")
        marking.rotation_euler[2] = angle
    for name, location, scale, seed in (
        ("spotBackL", (-0.46, 1.31, 0.690), (0.33, 0.45, 0.022), 6.4),
        ("spotBackR", (0.50, 0.88, 0.695), (0.29, 0.40, 0.022), 7.7),
        ("spotNape", (0.10, 1.70, 0.575), (0.22, 0.25, 0.020), 8.8),
    ):
        authored(irregular_patch(
            name, location, scale, spot, model, seed=seed, points=30,
            wobble_strength=0.70,
        ), "coat_marking", "soft_fur_spot")

    # Forelegs hang on the front cushion and carry child hoof caps, preserving
    # the layered construction when the runtime rotates an arm independently.
    for side, x, asymmetry in (("L", -0.49, 0.22), ("R", 0.49, -0.18)):
        arm = authored(sculpted_blob(
            f"arm{side}", (x, 1.35, -0.625), (0.17, 0.30, 0.115), milk,
            model, pear=0.28, asymmetry=asymmetry,
            bottom_flatten=0.32, segments=32, rings=20,
        ), "foreleg", "soft_fur")
        authored(sculpted_blob(
            f"handHoof{side}", (0, -0.72, -0.80), (0.76, 0.25, 0.22),
            hoof_mat, arm, boxiness=0.18, asymmetry=asymmetry,
            bottom_flatten=0.48, segments=22, rings=14,
        ), "fore_hoof", "keratin")
        authored(curve(
            f"handHoofSplit{side}", [(0, -0.08, 0), (0, 0.06, 0)],
            0.022, pupil, arm, (0, -0.76, -1.04), "eye_dark",
        ), "hoof_split", "eye_dark")

    # Four grounded hoof reads establish calf anatomy in profile and rear view.
    for side, x, asymmetry in (("L", -0.51, 0.20), ("R", 0.51, -0.17)):
        authored(sculpted_blob(
            f"foot{side}", (x, 0.18, -0.315), (0.29, 0.17, 0.34), milk_shadow,
            model, pear=-0.12, boxiness=0.16, asymmetry=asymmetry,
            bottom_flatten=0.64, segments=32, rings=20,
        ), "front_foot", "soft_fur_shadow")
        authored(sculpted_blob(
            f"hoof{side}", (x, 0.115, -0.605), (0.245, 0.105, 0.075), hoof_mat,
            model, boxiness=0.26, asymmetry=asymmetry,
            bottom_flatten=0.72, segments=28, rings=18,
        ), "front_hoof", "keratin")
        authored(curve(
            f"hoofSplit{side}", [(0, -0.055, 0), (0, 0.055, 0)],
            0.012, pupil, model, (x, 0.115, -0.681), "eye_dark",
        ), "hoof_split", "eye_dark")
        authored(sculpted_blob(
            f"rearHoof{side}", (x * 0.88, 0.14, 0.470), (0.23, 0.11, 0.13),
            hoof_mat, model, boxiness=0.24, asymmetry=-asymmetry,
            bottom_flatten=0.70, segments=26, rings=16,
        ), "rear_hoof", "keratin")

    # The tail exits the rump through a visible socket and arcs away from the
    # body so its silhouette survives rear, side and three-quarter views.
    authored(sculpted_blob(
        "tailBase", (0.635, 0.91, 0.600), (0.14, 0.16, 0.11), milk_shadow,
        model, pear=-0.12, asymmetry=0.18, segments=24, rings=16,
    ), "tail_socket", "soft_fur_shadow")
    tail_pivot = empty("tailPivot", model, (0.65, 0.93, 0.61))
    tail_pivot["part"] = "tail_root"
    authored(curve(
        "tail", [(0, 0, 0), (0.23, 0.04, 0.12), (0.37, 0.25, 0.20), (0.31, 0.43, 0.26)],
        0.052, milk_shadow, tail_pivot, role="soft_fur_shadow",
    ), "tail_cord", "soft_fur_shadow")
    authored(sculpted_blob(
        "tailTuft", (0.31, 0.46, 0.27), (0.145, 0.20, 0.13), spot,
        tail_pivot, pear=-0.20, asymmetry=0.25, segments=28, rings=18,
    ), "tail_tuft", "soft_fur_spot")
    return model


def build_goat() -> bpy.types.Object:
    # Mofujii shares the warm, tactile PBR band used by Komugi and Mochiushi,
    # but reads as an elderly goat from every view: a high rounded back, long
    # layered beard, white brows, segmented horns, cloven hooves and a cane.
    # Twelve reused surfaces keep material count and draw-call pressure under
    # control while retaining distinct wool, keratin, eye, skin and wood reads.
    wool = tune_character_surface(material(
        "Mofujii Wool - Toasted Oat", "#dfbf98", roughness=0.80,
        subsurface=0.060, coat=0.018, specular=0.29,
    ), sheen=0.11, sheen_roughness=0.69)
    wool_shadow = tune_character_surface(material(
        "Mofujii Wool - Warm Shadow", "#cda77f", roughness=0.83,
        subsurface=0.050, coat=0.014, specular=0.27,
    ), sheen=0.09, sheen_roughness=0.72)
    ivory = tune_character_surface(material(
        "Mofujii Wool - Elder Ivory", "#fff0d5", roughness=0.82,
        subsurface=0.075, coat=0.014, specular=0.28,
    ), sheen=0.13, sheen_roughness=0.74)
    ear_skin = tune_character_surface(material(
        "Mofujii Skin - Ear Rose", "#e99584", roughness=0.60,
        subsurface=0.105, coat=0.035, specular=0.33,
    ), sheen=0.035, sheen_roughness=0.55)
    horn_mat = tune_character_surface(material(
        "Mofujii Horn - Aged Keratin", "#8b735f", roughness=0.48,
        subsurface=0.018, coat=0.14, specular=0.40,
    ), sheen=0.012, sheen_roughness=0.45, ior=1.51)
    hoof_mat = tune_character_surface(material(
        "Mofujii Hoof - Dark Keratin", "#5a463c", roughness=0.50,
        subsurface=0.012, coat=0.12, specular=0.38,
    ), sheen=0.008, sheen_roughness=0.46, ior=1.51)
    eye_rim = tune_character_surface(material(
        "Mofujii Eye - Cocoa Rim", "#3b2d29", roughness=0.23,
        subsurface=0.0, coat=0.32, specular=0.49,
    ), sheen=0.0, ior=1.49)
    iris = tune_character_surface(material(
        "Mofujii Eye - Tea Amber", "#a86838", roughness=0.19,
        subsurface=0.0, coat=0.38, specular=0.52,
    ), sheen=0.0, ior=1.49)
    pupil = tune_character_surface(material(
        "Mofujii Eye - Deep Pupil", "#171416", roughness=0.13,
        subsurface=0.0, coat=0.43, specular=0.55,
    ), sheen=0.0, ior=1.50)
    catchlight = material(
        "Mofujii Eye - Catchlight", "#fffef8", roughness=0.09,
        subsurface=0.0, coat=0.48, specular=0.56,
    )
    nose_mat = tune_character_surface(material(
        "Mofujii Nose - Mulberry Leather", "#7e4a45", roughness=0.34,
        subsurface=0.050, coat=0.18, specular=0.42,
    ), sheen=0.012, sheen_roughness=0.42, ior=1.47)
    wood = material(
        "Mofujii Cane - Chestnut Wood", "#81543a", roughness=0.47,
        subsurface=0.0, coat=0.15, specular=0.38,
    )

    def authored(obj, part: str, material_role: str) -> bpy.types.Object:
        obj["part"] = part
        obj["material_role"] = material_role
        return obj

    model = empty("model")
    model["asset"] = "mofujii"
    model["design_version"] = "mofujii-hero-2"
    model["design_notes"] = "eight-direction elder goat; layered wool, face, horns, hooves, tail and cane"
    model["units"] = "meters"

    # The torso is a compact throwable bean with a visibly higher rump and a
    # tucked head.  Overlapping transition masses prevent a neck seam during
    # squash, grab and landing poses while preserving Mofujii's rounded back.
    authored(sculpted_blob(
        "body", (0, 1.00, 0.075), (0.96, 1.00, 0.73), wool, model,
        pear=0.62, boxiness=0.12, asymmetry=0.36, cheek_bulge=0.05,
        bottom_flatten=0.52, segments=54, rings=38,
    ), "primary_body", "soft_wool")
    authored(sculpted_blob(
        "backHump", (0.00, 1.45, 0.080), (0.72, 0.62, 0.48), wool,
        model, pear=0.34, boxiness=0.08, asymmetry=-0.22,
        bottom_flatten=0.10, segments=40, rings=28,
    ), "rounded_back", "soft_wool")
    authored(sculpted_blob(
        "headBlend", (0.0, 1.61, -0.005), (0.67, 0.48, 0.56), wool,
        model, pear=0.30, boxiness=0.07, asymmetry=0.14,
        bottom_flatten=0.12, segments=38, rings=26,
    ), "neck_transition", "soft_wool")
    authored(sculpted_blob(
        "head", (-0.010, 2.05, -0.045), (0.79, 0.68, 0.63), wool, model,
        pear=0.12, boxiness=0.18, asymmetry=-0.20, crown_dip=0.030,
        cheek_bulge=0.12, bottom_flatten=0.16, segments=56, rings=38,
    ), "primary_head", "soft_wool")

    # Broad low-frequency wool clumps extend the side and rear silhouettes.
    # They are intentionally few and large: readable hair flow without a forest
    # of static fragments or an excessive primitive count.
    rear_wool_specs = (
        ("napeRuffL", (-0.36, 1.72, 0.485), (0.30, 0.30, 0.15), ivory, 0.22),
        ("napeRuffR", (0.34, 1.69, 0.505), (0.31, 0.29, 0.15), ivory, -0.20),
        ("sideTuftL", (-0.84, 1.22, 0.155), (0.22, 0.30, 0.17), wool_shadow, 0.28),
        ("sideTuftR", (0.84, 1.31, 0.115), (0.22, 0.28, 0.17), wool_shadow, -0.25),
    )
    for name, location, scale, item_material, asymmetry in rear_wool_specs:
        authored(sculpted_blob(
            name, location, scale, item_material, model, pear=-0.14,
            asymmetry=asymmetry, segments=26, rings=16,
        ), "wool_flow_clump", "elder_wool" if item_material == ivory else "soft_wool_shadow")

    # A real muzzle bridge and nasal plane replace the former face decals.
    authored(sculpted_blob(
        "muzzle", (0, 1.87, -0.585), (0.37, 0.29, 0.145), ivory, model,
        pear=0.10, boxiness=0.14, asymmetry=0.08, cheek_bulge=0.10,
        segments=40, rings=26,
    ), "muzzle_cushion", "elder_wool")
    authored(sculpted_blob(
        "nose", (0, 1.915, -0.735), (0.120, 0.072, 0.032), nose_mat,
        model, boxiness=0.18, asymmetry=0.11, segments=28, rings=18,
    ), "nose_plane", "moist_glass")
    for side, x, asymmetry in (("L", -0.048, 0.12), ("R", 0.048, -0.12)):
        authored(sculpted_blob(
            f"nostril{side}", (x, 1.918, -0.765), (0.019, 0.014, 0.007),
            pupil, model, asymmetry=asymmetry, segments=16, rings=10,
        ), "nostril", "eye_glass")
    authored(curve(
        "mouthL", [(0, 0, 0), (-0.052, -0.034, 0), (-0.118, 0.006, 0)],
        0.013, pupil, model, (-0.004, 1.785, -0.735), "eye_dark",
    ), "mouth_line", "eye_dark")
    authored(curve(
        "mouthR", [(0, 0, 0), (0.052, -0.034, 0), (0.118, 0.006, 0)],
        0.013, pupil, model, (0.004, 1.785, -0.735), "eye_dark",
    ), "mouth_line", "eye_dark")
    pout = authored(curve(
        "pout", [(-0.13, 0, 0), (0, 0.060, 0), (0.13, 0, 0)],
        0.021, pupil, model, (0, 1.755, -0.746), "eye_dark",
    ), "expression_pout", "eye_dark")
    pout.hide_render = True

    # Each eye is one animation unit with rim, warm iris, pupil and two nested
    # catchlights.  Heavy white brows overlap the upper lid for an adorably
    # stern, elderly expression without flattening the eyeball itself.
    for side, x, asymmetry in (("L", -0.245, 0.10), ("R", 0.245, -0.10)):
        eye_root = empty(f"eye{side}", model, (x, 2.13, -0.625))
        eye_root["part"] = "eye_unit"
        authored(sculpted_blob(
            f"eyeRim{side}", (0, 0, 0), (0.110, 0.140, 0.039), eye_rim,
            eye_root, asymmetry=asymmetry, segments=34, rings=22,
        ), "eye_rim", "eye_glass")
        authored(sculpted_blob(
            f"eyeIris{side}", (0, -0.006, -0.042), (0.072, 0.096, 0.016),
            iris, eye_root, asymmetry=-asymmetry, segments=30, rings=20,
        ), "iris", "eye_glass")
        authored(sculpted_blob(
            f"eyePupil{side}", (0, 0.002, -0.059), (0.037, 0.065, 0.010),
            pupil, eye_root, asymmetry=asymmetry, segments=24, rings=16,
        ), "pupil", "eye_glass")
        authored(uv_sphere(
            f"eyeSpark{side}", (-0.033, 0.044, -0.071), (0.023, 0.029, 0.007),
            catchlight, eye_root, segments=18, rings=10,
        ), "catchlight_primary", "eye_glass")
        authored(uv_sphere(
            f"eyeSpark{side}2", (0.031, -0.043, -0.070), (0.010, 0.013, 0.005),
            catchlight, eye_root, segments=14, rings=8,
        ), "catchlight_secondary", "eye_glass")

        brow_root = empty(f"brow{side}", model, (x, 2.355, -0.590))
        brow_root["part"] = "elder_brow_unit"
        brow_root.rotation_euler[1] = -0.18 if side == "L" else 0.18
        for index, offset in enumerate((-0.070, 0.070)):
            authored(sculpted_blob(
                f"browPuff{side}{index}", (offset, index * 0.012, 0),
                (0.120, 0.090, 0.065), ivory, brow_root,
                pear=-0.12, asymmetry=(0.22 if side == "L" else -0.20),
                segments=24, rings=14,
            ), "white_brow_tuft", "elder_wool")

    # Long horizontal ears and backward-sweeping segmented horns provide the
    # species read in profile and from behind.  Inner-ear leather is parented to
    # each ear so the runtime's ear flick never separates the layers.
    for side, x, lean, asymmetry in (
        ("L", -0.775, -0.24, 0.24),
        ("R", 0.775, 0.23, -0.22),
    ):
        ear = authored(sculpted_blob(
            f"ear{side}", (x, 2.27, 0.015), (0.39, 0.205, 0.165), wool,
            model, pear=-0.30, boxiness=0.08, asymmetry=asymmetry,
            segments=38, rings=24,
        ), "outer_ear", "soft_wool")
        ear.rotation_euler[1] = lean
        authored(irregular_patch(
            f"earInner{side}", (0, 0, -0.82), (0.70, 0.60, 0.034),
            ear_skin, ear, seed=1.7 if side == "L" else 4.2,
            points=22, wobble_strength=0.44,
        ), "inner_ear", "soft_skin")

    for side, x, lean in (("L", -0.425, -0.13), ("R", 0.425, 0.13)):
        horn_root = authored(soft_cone(
            f"horn{side}", (x, 2.56, 0.080), 0.145, 0.36,
            (0.94, 1.0, 0.84), horn_mat, model, tip_ratio=0.68,
        ), "horn_lower", "keratin")
        horn_root.rotation_euler[1] = lean
        horn_root.rotation_euler[0] = 0.10
        authored(soft_cone(
            f"hornUpper{side}", ((0.018 if side == "L" else -0.018), 0.285, 0.045),
            0.112, 0.31, (0.94, 1.0, 0.84), horn_mat, horn_root,
            tip_ratio=0.14,
        ), "horn_tip", "keratin")
        for index, local_y, radius in ((0, -0.090, 0.139), (1, 0.075, 0.126)):
            authored(torus(
                f"hornBand{side}{index}", (0, local_y, 0), radius, 0.019,
                (0.94, 1.0, 0.84), hoof_mat, horn_root,
            ), "horn_growth_ring", "dark_keratin")

    # The beard is one animation root with six broad, tapering clumps.  Their
    # staggered depth and asymmetry keep the cascade dimensional in profile,
    # while the pointed final tuft remains readable at game distance.
    beard = empty("beard", model)
    beard["part"] = "beard_unit"
    beard_specs = (
        ("beardPuff0", (-0.225, 1.73, -0.690), (0.30, 0.27, 0.13), 0.26),
        ("beardPuff1", (0.225, 1.72, -0.700), (0.30, 0.28, 0.13), -0.24),
        ("beardPuff2", (-0.145, 1.47, -0.720), (0.27, 0.31, 0.13), 0.28),
        ("beardPuff3", (0.145, 1.45, -0.728), (0.27, 0.32, 0.13), -0.25),
        ("beardPuff4", (0.000, 1.18, -0.735), (0.29, 0.36, 0.12), 0.20),
        ("beardPuff5", (0.025, 0.925, -0.725), (0.19, 0.31, 0.10), -0.18),
    )
    for name, location, scale, asymmetry in beard_specs:
        authored(sculpted_blob(
            name, location, scale, ivory, beard, pear=-0.20,
            asymmetry=asymmetry, bottom_flatten=0.05,
            segments=30, rings=20,
        ), "beard_clump", "elder_wool")

    # Front legs overlap the body cushion, and four actual keratin contacts
    # make the anatomy read from front, side and rear instead of floating.
    authored(sculpted_blob(
        "armL", (-0.625, 1.26, -0.590), (0.165, 0.31, 0.120), wool, model,
        pear=0.28, asymmetry=0.25, bottom_flatten=0.28,
        segments=30, rings=18,
    ), "foreleg_relaxed", "soft_wool")
    authored(sculpted_blob(
        "armR", (0.625, 1.38, -0.635), (0.175, 0.29, 0.125), wool, model,
        pear=0.24, asymmetry=-0.23, bottom_flatten=0.26,
        segments=30, rings=18,
    ), "foreleg_cane", "soft_wool")
    authored(sculpted_blob(
        "canePaw", (0.785, 1.43, -0.765), (0.180, 0.155, 0.115), wool,
        model, pear=0.10, asymmetry=-0.20, segments=26, rings=16,
    ), "cane_grip_paw", "soft_wool")

    for side, x, asymmetry in (("L", -0.46, 0.21), ("R", 0.46, -0.19)):
        authored(sculpted_blob(
            f"foot{side}", (x, 0.18, -0.315), (0.27, 0.17, 0.31),
            wool_shadow, model, pear=-0.12, boxiness=0.15,
            asymmetry=asymmetry, bottom_flatten=0.64,
            segments=30, rings=18,
        ), "front_foot", "soft_wool_shadow")
        authored(sculpted_blob(
            f"hoof{side}", (x, 0.110, -0.585), (0.225, 0.100, 0.075),
            hoof_mat, model, boxiness=0.26, asymmetry=asymmetry,
            bottom_flatten=0.74, segments=26, rings=16,
        ), "front_hoof", "dark_keratin")
        authored(curve(
            f"hoofSplit{side}", [(0, -0.050, 0), (0, 0.052, 0)],
            0.012, pupil, model, (x, 0.110, -0.662), "eye_dark",
        ), "hoof_split", "eye_dark")
        authored(sculpted_blob(
            f"rearHoof{side}", (x * 0.84, 0.125, 0.465),
            (0.205, 0.100, 0.125), hoof_mat, model, boxiness=0.24,
            asymmetry=-asymmetry, bottom_flatten=0.72,
            segments=24, rings=14,
        ), "rear_hoof", "dark_keratin")

    # A short raised tail balances the cane in side/rear silhouettes.  The root
    # remains independently animatable for future grab and impact reactions.
    authored(sculpted_blob(
        "tailBase", (-0.565, 0.94, 0.585), (0.135, 0.155, 0.110),
        wool_shadow, model, pear=-0.12, asymmetry=-0.18,
        segments=22, rings=14,
    ), "tail_socket", "soft_wool_shadow")
    tail_pivot = empty("tailPivot", model, (-0.58, 0.97, 0.60))
    tail_pivot["part"] = "tail_root"
    authored(curve(
        "tail", [(0, 0, 0), (-0.16, 0.07, 0.11), (-0.28, 0.22, 0.19)],
        0.045, wool_shadow, tail_pivot, role="soft_wool_shadow",
    ), "tail_cord", "soft_wool_shadow")
    authored(sculpted_blob(
        "tailTuft", (-0.31, 0.26, 0.22), (0.145, 0.18, 0.12), ivory,
        tail_pivot, pear=-0.22, asymmetry=-0.25, segments=24, rings=16,
    ), "tail_tuft", "elder_wool")

    # The cane is a named animation root, with an uninterrupted bent wood shaft,
    # a subtle contrasting grain, a grip collar and a dark ground ferrule.  It
    # sits in front of the body so it remains legible at the default 3/4 camera.
    cane = empty("cane", model, (0.94, 0.105, -0.825))
    cane["part"] = "cane_unit"
    cane["interactive"] = "cane"
    authored(curve(
        "caneShaft",
        [(0, 0, 0), (0.012, 0.56, 0), (-0.010, 1.12, 0),
         (0.025, 1.34, 0), (0.135, 1.51, 0), (0.310, 1.47, 0)],
        0.055, wood, cane, role="wood",
    ), "cane_wood", "wood")
    authored(curve(
        "caneGrain",
        [(-0.012, 0.17, -0.054), (0.017, 0.58, -0.055),
         (-0.018, 0.92, -0.054), (0.012, 1.23, -0.053)],
        0.008, hoof_mat, cane, role="wood_grain",
    ), "cane_grain", "dark_keratin")
    authored(torus(
        "caneGripCollar", (0.035, 1.335, 0), 0.059, 0.013,
        (1, 1, 1), horn_mat, cane, role="keratin",
    ), "grip_collar", "keratin")
    authored(cylinder(
        "caneFerrule", (0, 0.050, 0), 0.060, 0.100,
        (1, 1, 1), hoof_mat, cane, role="keratin", vertices=24,
    ), "ground_ferrule", "dark_keratin")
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


def render_turnaround_views(name: str, center_height: float, ortho_scale: float) -> None:
    """Render measurement-friendly orthographic front/right/back views.

    The perspective beauty preview is useful for mood but invalid for checking a
    turnaround.  These fixed views are the mandatory modelling QA artifacts.
    """
    scene = bpy.context.scene
    camera = scene.camera
    camera.data.type = "ORTHO"
    camera.data.ortho_scale = ortho_scale
    scene.render.resolution_x = 520
    scene.render.resolution_y = 620
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    scene.world.color = (0.91, 0.88, 0.82)
    for obj in scene.objects:
        if obj.name == "Preview Ground":
            obj.hide_render = True
    # A neutral rear fill prevents the back view from being judged under a
    # different exposure than the front view.
    bpy.ops.object.light_add(type="AREA", location=(0, -4.5, 5.0))
    rear_fill = bpy.context.object
    rear_fill.name = "Turnaround Neutral Fill"
    rear_fill.data.energy = 650
    rear_fill.data.size = 5.0
    look_at(rear_fill, (0, 0, center_height))
    views = {
        "front": ((0, 8.0, center_height), (0, 0, center_height)),
        "right": ((8.0, 0, center_height), (0, 0, center_height)),
        "back": ((0, -8.0, center_height), (0, 0, center_height)),
    }
    for view_name, (location, target) in views.items():
        camera.location = location
        look_at(camera, target)
        scene.render.filepath = str(TURNAROUND_DIR / f"{name}-{view_name}.png")
        bpy.ops.render.render(write_still=True)


def generate_character(name: str, builder) -> None:
    reset_scene()
    root = builder()
    export_glb(f"{name}.glb", [root])
    if name == "komugi":
        setup_preview(camera_location=(3.7, 6.7, 3.25), target=(0, 0, 1.52), ground_size=14.0)
    elif name == "mochiushi":
        setup_preview(camera_location=(4.1, 7.3, 3.25), target=(0, 0, 1.35), ground_size=14.0)
    else:
        setup_preview()
    save_and_render(name)
    if name == "komugi":
        render_turnaround_views(name, center_height=1.42, ortho_scale=3.28)
    elif name == "mochiushi":
        render_turnaround_views(name, center_height=1.34, ortho_scale=3.12)
    else:
        render_turnaround_views(name, center_height=1.48, ortho_scale=3.38)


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


# ---------------------------------------------------------------------------
# Canonical turnaround builds
# ---------------------------------------------------------------------------
# These builders deliberately follow references/characters rather than the
# earlier "hero-2" interpretations above.  The reference sheets are the design
# authority; extra surface detail is allowed only when it does not alter an
# approved silhouette, marking map or facial landmark.


def build_komugi_turnaround_v3() -> bpy.types.Object:
    orange = tune_character_surface(material(
        "Komugi V3 - Wheat Fur", "#f19a45", roughness=0.72,
        subsurface=0.055, coat=0.018, specular=0.27,
    ), sheen=0.12, sheen_roughness=0.78)
    stripe = tune_character_surface(material(
        "Komugi V3 - Wheat Stripe", "#df8136", roughness=0.74,
        subsurface=0.045, coat=0.015, specular=0.25,
    ), sheen=0.10, sheen_roughness=0.80)
    cream = tune_character_surface(material(
        "Komugi V3 - Cream Fur", "#fff1d6", roughness=0.75,
        subsurface=0.065, coat=0.015, specular=0.26,
    ), sheen=0.13, sheen_roughness=0.80)
    inner = tune_character_surface(material(
        "Komugi V3 - Ear Rose", "#fc8f6a", roughness=0.66,
        subsurface=0.085, coat=0.025, specular=0.29,
    ), sheen=0.05, sheen_roughness=0.68)
    ink = material("Komugi V3 - Cocoa Ink", "#3b271f", roughness=0.46, coat=0.05, specular=0.32)
    paw = material("Komugi V3 - Paw Line", "#d27b56", roughness=0.62, coat=0.02, specular=0.27)
    blue = material("Frustration Drop", "#9edce5", roughness=0.24, coat=0.28, specular=0.46)

    model = empty("model")
    model["asset"] = "komugi"
    model["design_version"] = "komugi-turnaround-3"
    model["reference"] = "references/characters/komugi-turnaround.png"
    model["approved_views"] = "front,right,back"

    # Reference ratio: the oversized head owns roughly 71% of the visible
    # height; the torso is intentionally tiny and almost hidden by the jaw.
    sculpted_blob(
        "body", (0, 0.56, 0.035), (0.54, 0.53, 0.41), orange, model,
        pear=0.18, boxiness=0.10, bottom_flatten=0.58,
        segments=48, rings=32,
    )
    sculpted_blob(
        "head", (0, 1.857, 0.0), (1.20, 0.995, 0.98), orange, model,
        boxiness=0.82, crown_dip=0.095, cheek_bulge=0.05,
        bottom_flatten=0.20, segments=64, rings=44,
    )

    # Broad triangular ears are integrated into the head silhouette.  No crown
    # tufts or coloured back tips appear on the approved sheet.
    left_ear = soft_cone("leftEar", (-0.72, 2.673, 0.02), 0.43, 0.71, (1.03, 1.0, 0.62), orange, model, tip_ratio=0.10)
    right_ear = soft_cone("rightEar", (0.72, 2.673, 0.02), 0.43, 0.71, (1.03, 1.0, 0.62), orange, model, tip_ratio=0.10)
    left_ear.rotation_euler[1] = -0.08
    right_ear.rotation_euler[1] = 0.08
    inner_l = soft_cone("innerL", (-0.72, 2.653, -0.150), 0.205, 0.42, (0.90, 1.0, 0.28), inner, model, tip_ratio=0.12)
    inner_r = soft_cone("innerR", (0.72, 2.653, -0.150), 0.205, 0.42, (0.90, 1.0, 0.28), inner, model, tip_ratio=0.12)
    inner_l.rotation_euler[1] = -0.08
    inner_r.rotation_euler[1] = 0.08

    # The reference muzzle is a simple double lobe.  It is not a ruff, blush,
    # whisker pad or protruding realistic snout.
    # Shallow overlapping pads reproduce the reference's cream double lobe.
    # Their reduced depth keeps the shape graphic while retaining a soft 3D
    # rim during close camera interaction.
    sculpted_blob("maskL", (-0.24, 1.12, -0.735), (0.47, 0.235, 0.040), cream, model, boxiness=0.08, segments=40, rings=24)
    sculpted_blob("maskR", (0.24, 1.12, -0.735), (0.47, 0.235, 0.040), cream, model, boxiness=0.08, segments=40, rings=24)
    empty("cheekL", model, (-0.56, 1.31, -0.79))
    empty("cheekR", model, (0.56, 1.31, -0.79))

    for side, x in (("L", -0.375), ("R", 0.375)):
        sculpted_blob(f"eye{side}", (x, 1.40, -1.020), (0.082, 0.115, 0.022), ink, model, segments=28, rings=18)
        # Runtime compatibility nodes remain non-visual because the sheet has
        # solid eyes without separate irises or sparkle discs.
        empty(f"eyeSpark{side}", model, (x, 1.40, -1.05))
        empty(f"eyeSpark{side}2", model, (x, 1.40, -1.05))
    brow_l = curve("browL", [(-0.082, 0.03, 0), (0.082, -0.03, 0)], 0.020, ink, model, (-0.375, 1.64, -1.000))
    brow_r = curve("browR", [(-0.082, -0.03, 0), (0.082, 0.03, 0)], 0.020, ink, model, (0.375, 1.64, -1.000))
    brow_l.rotation_euler[1] = -0.04
    brow_r.rotation_euler[1] = 0.04
    rounded_triangle_patch("nose", (0, 1.23, -0.800), 0.105, 0.075, 0.016, ink, model, "nose")
    curve("mouthL", [(0, 0.035, 0), (-0.065, -0.045, 0)], 0.015, ink, model, (-0.005, 1.19, -0.785))
    curve("mouthR", [(0, 0.035, 0), (0.065, -0.045, 0)], 0.015, ink, model, (0.005, 1.19, -0.785))
    pout = curve("pout", [(-0.09, 0, 0), (0, 0.045, 0), (0.09, 0, 0)], 0.019, ink, model, (0, 1.17, -0.788))
    pout.hide_render = True

    for index, x in enumerate((-0.25, 0.0, 0.25)):
        ellipsoid_surface_patch(
            f"stripeFront{index}", (x, 2.45 + (0.014 if index == 1 else 0)),
            (0.050, 0.205 if index == 1 else 0.175),
            (1.20, 0.995, 0.98), 1.857, stripe, model,
            surface="front", seed=2.0 + index * 1.4,
            points=24, rings=5, offset=0.075,
        )

    sculpted_blob("belly", (0, 0.47, -0.415), (0.26, 0.29, 0.035), cream, model, boxiness=0.08, segments=34, rings=22)
    for side, x, direction in (("L", -0.33, -1), ("R", 0.33, 1)):
        arm = empty(f"arm{side}", model, (x, 0.68, 0.0))
        front_paw = sculpted_blob(f"frontPaw{side}", (0, 0, -0.405), (0.13, 0.17, 0.075), orange, arm, pear=0.12, segments=30, rings=18)
        front_paw.rotation_euler[1] = direction * 0.26
        sculpted_blob(f"rearPaw{side}", (direction * 0.075, -0.02, 0.385), (0.12, 0.15, 0.070), orange, arm, pear=0.10, segments=28, rings=18)
        empty(f"pawPad{side}", arm, (0, -0.06, -0.48))
        for claw_index, dx in enumerate((-0.036, 0.0, 0.036)):
            curve(f"finger{side}{claw_index}", [(0, 0.02, 0), (0, -0.02, 0)], 0.005, ink, arm, (dx, -0.06, -0.491))
        sculpted_blob(f"foot{side}", (x * 0.88, 0.10, -0.05), (0.11, 0.07, 0.18), orange, model, bottom_flatten=0.72, segments=28, rings=18)

    tail_pivot = empty("tailPivot", model, (0.42, 0.46, 0.28))
    curve("tail", [(0, 0, 0), (0.06, 0.01, 0.14), (0.12, 0.14, 0.26), (0.08, 0.27, 0.31)], 0.072, orange, tail_pivot)
    sculpted_blob("tailTip", (0.08, 0.27, 0.31), (0.082, 0.090, 0.078), orange, tail_pivot, pear=-0.18, segments=24, rings=16)
    # Two low, shallow arcs create the tiny W-shaped rear-leg separation from
    # the sheet.  Keeping them close to the feet avoids the former face-like
    # floating chevron.
    curve("rumpLineL", [(-0.20, 0.04, 0), (-0.11, -0.035, 0), (0.0, 0.025, 0)], 0.013, ink, model, (0, 0.205, 0.455))
    curve("rumpLineR", [(0.20, 0.04, 0), (0.11, -0.035, 0), (0.0, 0.025, 0)], 0.013, ink, model, (0, 0.205, 0.455))
    drop_l = uv_sphere("frustrationDropL", (-0.50, 1.53, -0.94), (0.035, 0.080, 0.020), blue, model, segments=18, rings=10)
    drop_r = uv_sphere("frustrationDropR", (0.50, 1.53, -0.94), (0.035, 0.080, 0.020), blue, model, segments=18, rings=10)
    drop_l.hide_render = drop_r.hide_render = True
    return model


def build_mochiushi_turnaround_v3() -> bpy.types.Object:
    milk = tune_character_surface(material(
        "Mochiushi V3 - Warm Milk", "#fae8d5", roughness=0.78,
        subsurface=0.060, coat=0.016, specular=0.28,
    ), sheen=0.11, sheen_roughness=0.78)
    spot = tune_character_surface(material(
        "Mochiushi V3 - Cocoa Patch", "#594746", roughness=0.76,
        subsurface=0.035, coat=0.016, specular=0.27,
    ), sheen=0.08, sheen_roughness=0.76)
    cheek = tune_character_surface(material(
        "Mochiushi V3 - Strawberry Cheek", "#f59783", roughness=0.64,
        subsurface=0.090, coat=0.025, specular=0.29,
    ), sheen=0.05, sheen_roughness=0.68)
    belly_mat = tune_character_surface(material(
        "Mochiushi V3 - Custard Belly", "#fbd08e", roughness=0.72,
        subsurface=0.060, coat=0.018, specular=0.27,
    ), sheen=0.08, sheen_roughness=0.74)
    ink = material("Mochiushi V3 - Cocoa Ink", "#3b2e27", roughness=0.45, coat=0.05, specular=0.31)

    model = empty("model")
    model["asset"] = "mochiushi"
    model["design_version"] = "mochiushi-turnaround-3"
    model["reference"] = "references/characters/mochiushi-turnaround.png"
    model["approved_views"] = "front,right,back"

    # One continuous pear-shaped mass is the defining turnaround feature.
    # `head` is an animation/control node, not a second outlined skull.
    body_radii = (1.00, 1.32, 1.04)
    body_center_y = 1.35
    sculpted_blob(
        "body", (0, body_center_y, 0.03), body_radii, milk, model,
        pear=0.58, boxiness=0.0, crown_dip=0.0, cheek_bulge=0.02,
        bottom_flatten=0.56, segments=64, rings=44,
    )
    empty("head", model, (0, 1.95, 0))

    # Huge circular cheeks are the visual hook.  They stay shallow so the side
    # view remains a single bean instead of gaining a protruding snout.
    sculpted_blob("cheekL", (-0.50, 1.78, -0.76), (0.35, 0.32, 0.32), cheek, model, boxiness=0.03, segments=42, rings=28)
    sculpted_blob("cheekR", (0.50, 1.78, -0.76), (0.35, 0.32, 0.32), cheek, model, boxiness=0.03, segments=42, rings=28)
    ellipsoid_surface_patch(
        "belly", (0.0, 1.10), (0.88, 0.75), body_radii, body_center_y,
        belly_mat, model, surface="front", seed=0.8, points=44, rings=8,
        pear=0.58, body_center_z=0.03, offset=0.034,
    )

    for side, x, direction in (("L", -0.78, -1), ("R", 0.78, 1)):
        ear = sculpted_blob(
            f"ear{side}", (x, 2.06 if side == "L" else 2.10, -0.10),
            (0.48 if side == "L" else 0.52, 0.20, 0.18),
            milk, model, pear=-0.26,
            asymmetry=direction * 0.18, segments=38, rings=24,
        )
        ear.rotation_euler[1] = direction * (0.72 if side == "L" else 0.62)
        ear_spot = sculpted_blob(
            f"earSpot{side}", (x + direction * 0.035, 2.10 if side == "L" else 2.14, -0.285),
            (0.28 if side == "L" else 0.26, 0.15, 0.060), spot, model,
            pear=-0.18, segments=28, rings=18,
        )
        ear_spot.rotation_euler[1] = ear.rotation_euler[1]
        arm_x = -0.25 if side == "L" else 0.25
        sculpted_blob(f"arm{side}", (arm_x, 1.50, -1.015), (0.12, 0.10, 0.070), milk, model, pear=0.10, segments=28, rings=18)
        for finger_index, dx in enumerate((-0.038, 0.0, 0.038)):
            curve(f"finger{side}{finger_index}", [(0, 0.018, 0), (0, -0.018, 0)], 0.0045, ink, model, (arm_x + dx, 1.49, -1.091))
        foot_x = -0.78 if side == "L" else 0.78
        sculpted_blob(f"foot{side}", (foot_x, 0.27, -0.12), (0.15, 0.075, 0.18), milk, model, bottom_flatten=0.78, segments=28, rings=18)

    # The sheet includes two very short rounded horn nubs, largely hidden by
    # the ears in front view.
    for side, x, direction in (("L", -0.34, -1), ("R", 0.34, 1)):
        sculpted_blob(f"horn{side}", (x, 2.61, 0.02), (0.09, 0.14, 0.08), spot, model, pear=-0.18, segments=24, rings=16)

    # The sheet uses tiny horizontal eyes and a nearly invisible mouth; no
    # glossy iris/pupil stack or protruding leather muzzle is introduced.
    for side, x in (("L", -0.19), ("R", 0.19)):
        sculpted_blob(f"eye{side}", (x, 1.82, -1.025), (0.060, 0.035, 0.018), ink, model, boxiness=0.15, segments=22, rings=14)
    sculpted_blob("nose", (0, 1.75, -1.035), (0.032, 0.020, 0.012), ink, model, segments=18, rings=10)
    mouth_l = curve("mouthL", [(0, 0, 0), (-0.035, -0.004, 0)], 0.008, ink, model, (-0.003, 1.70, -1.040))
    mouth_r = curve("mouthR", [(0, 0, 0), (0.035, -0.004, 0)], 0.008, ink, model, (0.003, 1.70, -1.040))
    mouth_l.hide_render = mouth_r.hide_render = True
    pout = curve("pout", [(-0.07, 0, 0), (0, 0.035, 0), (0.07, 0, 0)], 0.014, ink, model, (0, 1.70, -1.042))
    pout.hide_render = True

    # View-specific coat map projected directly onto the body ellipsoid.  The
    # zero-thickness curved patches cannot turn into rods in adjacent views.
    for name, center, half_size, seed in (
        ("spotFrontCrownL", (0.35, 2.31), (0.24, 0.24), 1.1),
        ("spotFrontShoulderR", (-0.86, 1.19), (0.085, 0.18), 2.4),
        ("spotFrontLowerR", (-0.91, 0.78), (0.075, 0.22), 3.3),
    ):
        ellipsoid_surface_patch(name, center, half_size, body_radii, body_center_y, spot, model, surface="front", seed=seed, pear=0.58, body_center_z=0.03, offset=0.034)
    for name, center, half_size, seed in (
        ("spotSideShoulderR", (0.63, 1.79), (0.06, 0.16), 4.5),
        ("spotSideBellyR", (0.50, 1.05), (0.42, 0.52), 5.8),
    ):
        ellipsoid_surface_patch(name, center, half_size, body_radii, body_center_y, spot, model, surface="right", seed=seed, points=40, rings=7, pear=0.58, body_center_z=0.03, offset=0.034)
    for name, center, half_size, seed in (
        ("spotBackUpperR", (0.44, 2.24), (0.24, 0.31), 7.0),
        ("spotBackLowerL", (-0.58, 0.95), (0.34, 0.43), 8.2),
        ("spotBackCenterR", (0.45, 1.31), (0.19, 0.17), 9.4),
        ("spotBackLowerR", (0.76, 0.88), (0.20, 0.36), 10.6),
    ):
        ellipsoid_surface_patch(name, center, half_size, body_radii, body_center_y, spot, model, surface="back", seed=seed, points=40, rings=7, pear=0.58, body_center_z=0.03, offset=0.034)

    # The approved tail is a compact rear curl, not a long animated cord.
    tail_root = empty("tailRoot", model, (0, 0.37, 0.86))
    curve("tail", [(0, 0, 0), (0.10, -0.03, 0.05), (0.12, -0.10, 0.085), (0.03, -0.16, 0.07), (-0.035, -0.10, 0.025)], 0.050, milk, tail_root)
    sculpted_blob("tailTip", (-0.035, -0.10, 0.025), (0.060, 0.070, 0.052), spot, tail_root, pear=-0.18, segments=20, rings=12)
    return model


def build_mofujii_reference_v3() -> bpy.types.Object:
    wool = tune_character_surface(material(
        "Mofujii V3 - Oat Wool", "#e7c7a7", roughness=0.80,
        subsurface=0.060, coat=0.015, specular=0.27,
    ), sheen=0.12, sheen_roughness=0.80)
    ivory = tune_character_surface(material(
        "Mofujii V3 - Beard Ivory", "#fff0d5", roughness=0.82,
        subsurface=0.070, coat=0.012, specular=0.26,
    ), sheen=0.13, sheen_roughness=0.82)
    ear_skin = material("Mofujii V3 - Ear Rose", "#ec9a85", roughness=0.66, subsurface=0.08, coat=0.02, specular=0.29)
    horn = material("Mofujii V3 - Horn Taupe", "#80685b", roughness=0.54, coat=0.08, specular=0.34)
    ink = material("Mofujii V3 - Cocoa Ink", "#49372f", roughness=0.44, coat=0.06, specular=0.32)
    nose_mat = material("Mofujii V3 - Nose", "#70504a", roughness=0.40, coat=0.10, specular=0.36)
    wood = material("Mofujii V3 - Cane Wood", "#80553d", roughness=0.48, coat=0.10, specular=0.35)

    model = empty("model")
    model["asset"] = "mofujii"
    model["design_version"] = "mofujii-front-authority-3"
    model["reference"] = "references/characters/mofujii-front-reference.png"
    model["approved_views"] = "front"
    model["provisional_views"] = "right,back"

    sculpted_blob(
        "body", (0, 1.14, 0.05), (1.55, 1.14, 1.00), wool, model,
        pear=0.66, boxiness=0.10, crown_dip=0.02, bottom_flatten=0.58,
        segments=64, rings=44,
    )
    sculpted_blob(
        "head", (0, 2.13, -0.24), (0.78, 0.53, 0.76), wool, model,
        pear=0.10, boxiness=0.15, cheek_bulge=0.06,
        segments=52, rings=36,
    )

    for side, x, direction in (("L", -0.58, -1), ("R", 0.58, 1)):
        horn_obj = soft_cone(f"horn{side}", (x, 2.61, -0.08), 0.17, 0.38, (0.86, 1.0, 0.76), horn, model, tip_ratio=0.36)
        horn_obj.rotation_euler[1] = direction * 0.28
        ear_obj = sculpted_blob(f"ear{side}", (x * 1.43, 2.06, -0.18), (0.40, 0.18, 0.17), wool, model, pear=-0.28, segments=36, rings=22)
        ear_obj.rotation_euler[1] = direction * 0.62
        inner_obj = sculpted_blob(f"earInner{side}", (0, 0, -0.88), (0.68, 0.62, 0.035), ear_skin, ear_obj, pear=-0.22, segments=24, rings=16)
        inner_obj.scale.y *= 0.40

    # Small sleepy eyes and oversized cloud brows match the supplied front art.
    for side, x in (("L", -0.27), ("R", 0.27)):
        sculpted_blob(f"eye{side}", (x, 2.18, -1.000), (0.070, 0.038, 0.018), ink, model, segments=22, rings=14)
        brow_root = empty(f"brow{side}", model, (x, 2.39, -0.982))
        cloud_union_patch(
            f"browPuff{side}",
            [(-0.072, 0.0, 0.17, 0.12), (0.072, 0.005, 0.17, 0.12)],
            0.0, 0.035, ivory, brow_root, samples=48,
        )
    sculpted_blob("nose", (0, 2.10, -1.010), (0.115, 0.070, 0.025), nose_mat, model, segments=26, rings=16)
    curve("mouthL", [(0, 0, 0), (-0.055, -0.025, 0)], 0.012, ink, model, (-0.004, 2.02, -1.018))
    curve("mouthR", [(0, 0, 0), (0.055, -0.025, 0)], 0.012, ink, model, (0.004, 2.02, -1.018))
    pout = curve("pout", [(-0.09, 0, 0), (0, 0.04, 0), (0.09, 0, 0)], 0.017, ink, model, (0, 2.00, -1.020))
    pout.hide_render = True

    beard = empty("beard", model)
    upper_lobes = []
    lower_lobes = []
    for index in range(4):
        width = 0.30
        x = (index - 1.5) * (width * 1.15)
        upper_lobes.append((x, 1.68, width, 0.31))
    for index in range(4):
        width = 0.33
        x = (index - 1.5) * (width * 1.10)
        lower_lobes.append((x, 1.14, width, 0.35))
    cloud_union_patch("beardPuffUpper", upper_lobes, -1.015, 0.082, ivory, beard, samples=108)
    cloud_union_patch("beardPuffLower", lower_lobes, -1.040, 0.084, ivory, beard, samples=108)

    for side, x, direction in (("L", -1.07, -1), ("R", 1.07, 1)):
        sculpted_blob(f"arm{side}", (x, 0.98, -0.62), (0.18, 0.28, 0.15), wool, model, pear=0.20, segments=28, rings=18)
        sculpted_blob(f"foot{side}", (x * 0.56, 0.08, -0.18), (0.25, 0.11, 0.25), wool, model, bottom_flatten=0.74, segments=28, rings=18)

    cane_root = empty("cane", model, (-1.16, 0.92, -0.78))
    cylinder("caneShaft", (0, -0.02, 0), 0.055, 1.62, (1, 1, 1), wood, cane_root, vertices=28)
    hook = curve("caneHook", [(0, 0.78, 0), (0, 0.98, 0), (-0.12, 1.10, 0), (-0.24, 1.02, 0), (-0.22, 0.88, 0)], 0.055, wood, cane_root)
    hook.rotation_euler[2] = 0.0
    return model


REQUESTED_ASSETS = set(sys.argv[sys.argv.index("--") + 2 :]) if "--" in sys.argv else set()
if not REQUESTED_ASSETS or "komugi" in REQUESTED_ASSETS:
    generate_character("komugi", build_komugi_turnaround_v3)
if not REQUESTED_ASSETS or "mochiushi" in REQUESTED_ASSETS:
    generate_character("mochiushi", build_mochiushi_turnaround_v3)
if not REQUESTED_ASSETS or "mofujii" in REQUESTED_ASSETS:
    generate_character("mofujii", build_mofujii_reference_v3)
if not REQUESTED_ASSETS or "town_kit" in REQUESTED_ASSETS:
    generate_town()
print(f"Generated Blender assets in {MODEL_DIR}")
