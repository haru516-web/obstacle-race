"""Build a production-ready hero-prop pack for Muu no Machi.

The five assets in this file are deliberately authored as separate hierarchies.
Every visible construction part stays editable, named and carries semantic GLTF
extras.  This costs more objects than a background prop kit, but lets Three.js
highlight, animate or replace details without reopening Blender.

Run with Blender 5.x:
  blender --background --factory-startup --python blender/generate_hero_props.py -- <project-root>
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path(sys.argv[sys.argv.index("--") + 1]).resolve() if "--" in sys.argv else Path.cwd()
MODEL_DIR = ROOT / "public" / "models"
BLEND_DIR = ROOT / "blender" / "output"
PREVIEW_DIR = ROOT / "blender" / "previews"
for folder in (MODEL_DIR, BLEND_DIR, PREVIEW_DIR):
    folder.mkdir(parents=True, exist_ok=True)


def srgb(hex_color: str, alpha: float = 1.0):
    value = hex_color.removeprefix("#")
    channels = [int(value[index:index + 2], 16) / 255.0 for index in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return (*linear, alpha)


def reset_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in list(bpy.data.collections):
        if collection.name != "Collection":
            bpy.data.collections.remove(collection)
    for blocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for block in list(blocks):
            blocks.remove(block)


def pbr(name, color, roughness=0.6, metallic=0.0, coat=0.0, emission=None, emission_strength=0.0,
        procedural_grain=False):
    found = bpy.data.materials.get(name)
    if found:
        return found
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = srgb(color)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = srgb(color)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    if shader.inputs.get("Coat Weight"):
        shader.inputs["Coat Weight"].default_value = coat
        shader.inputs["Coat Roughness"].default_value = 0.28
    if emission:
        emission_input = shader.inputs.get("Emission Color") or shader.inputs.get("Emission")
        if emission_input:
            emission_input.default_value = srgb(emission)
        if shader.inputs.get("Emission Strength"):
            shader.inputs["Emission Strength"].default_value = emission_strength
    # This fine bump remains in the source Blend.  The GLB uses modeled grain,
    # seams and chips because procedural nodes are not portable to WebGL.
    if procedural_grain:
        nodes = mat.node_tree.nodes
        links = mat.node_tree.links
        noise = nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 8.0
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = 0.72
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.14
        bump.inputs["Distance"].default_value = 0.035
        links.new(noise.outputs["Fac"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    mat["pbr_role"] = name
    return mat


MAT = {}


def make_materials():
    MAT.update({
        "ink": pbr("HP Ink Black", "#302d2a", 0.43, 0.72),
        "iron": pbr("HP Forged Iron", "#252c2c", 0.34, 0.82),
        "iron_wear": pbr("HP Iron Worn Edge", "#6f7470", 0.38, 0.72),
        "brass": pbr("HP Aged Brass", "#9d7139", 0.32, 0.76),
        "brass_light": pbr("HP Polished Brass", "#d6a95a", 0.24, 0.82, 0.12),
        "red": pbr("HP Bakery Carmine", "#a94338", 0.42, 0.38, 0.10),
        "red_chip": pbr("HP Carmine Chips", "#e2a38e", 0.64),
        "green": pbr("HP Mailbox Sage", "#4f796e", 0.50, 0.35),
        "green_chip": pbr("HP Sage Paint Chips", "#b1c4ae", 0.70),
        "wood": pbr("HP Oiled Chestnut", "#7b4b2d", 0.57, procedural_grain=True),
        "wood_light": pbr("HP Honey Oak", "#b97841", 0.60, procedural_grain=True),
        "wood_edge": pbr("HP Sunworn Wood", "#d6a46b", 0.78),
        "wood_dark": pbr("HP End Grain", "#4c2e22", 0.73),
        "rubber": pbr("HP Tire Rubber", "#171a19", 0.83),
        "leather": pbr("HP Saddle Leather", "#593529", 0.64, coat=0.05, procedural_grain=True),
        "bread": pbr("HP Bread Crust", "#c87931", 0.72, procedural_grain=True),
        "bread_light": pbr("HP Bread Score", "#f0c478", 0.80),
        "canvas": pbr("HP Flour Canvas", "#ddd0b5", 0.93, procedural_grain=True),
        "paper": pbr("HP Letter Paper", "#f3e8cf", 0.88),
        "blue": pbr("HP Post Ribbon", "#477b93", 0.65),
        "glass": pbr("HP Frosted Lamp Glass", "#f7dba2", 0.20, 0.0, 0.22, "#ffd285", 2.3),
        "leaf": pbr("HP Climbing Leaf", "#497341", 0.80),
        "leaf_dry": pbr("HP Fallen Leaf", "#a4592f", 0.90),
        "scarf": pbr("HP Forgotten Scarf", "#b9534b", 0.94, procedural_grain=True),
        "cream": pbr("HP Enamel Cream", "#eadcc0", 0.47, 0.18, 0.10),
        "coffee": pbr("HP Coffee", "#3b2117", 0.38),
    })


def move_to_collection(obj, collection):
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)


def asset_root(asset_id, display_name, position, story):
    collection = bpy.data.collections.new(f"HP_{asset_id}")
    bpy.context.scene.collection.children.link(collection)
    root = bpy.data.objects.new(asset_id, None)
    collection.objects.link(root)
    root.location = position
    root.empty_display_type = "CIRCLE"
    root.empty_display_size = 0.42
    root["asset"] = "hero_prop"
    root["asset_id"] = asset_id
    root["display_name"] = display_name
    root["story"] = story
    root["units"] = "meters"
    root["interaction_anchor"] = "root"
    root["grounded_origin"] = True
    root["runtime_merge_policy"] = "merge non-interactive parts by material"
    root["mobile_lod_policy"] = "omit micro details below 90px screen height"
    return root, collection


def tag(obj, root, part, material_role=None):
    if root is not None:
        obj.parent = root
    obj["part"] = part
    micro_tokens = ("spoke", "nail", "bolt", "chip", "wear", "crumb", "fringe", "score", "grain", "mark")
    secondary_tokens = ("rail", "handle", "hinge", "collar", "cable", "chain", "leaf", "ribbon", "strap")
    obj["detail_tier"] = (
        "micro" if any(token in part for token in micro_tokens)
        else "secondary" if any(token in part for token in secondary_tokens)
        else "primary"
    )
    if root is not None:
        obj["asset_id"] = root["asset_id"]
    if material_role:
        obj["material_role"] = material_role
    return obj


def apply_bevel(obj, width=0.025, segments=3):
    bevel = obj.modifiers.new("Crafted edge bevel", "BEVEL")
    bevel.width = width
    bevel.segments = segments
    bevel.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    obj.select_set(False)


def box(name, root, collection, location, scale, mat, part, bevel=0.025, rotation=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        apply_bevel(obj, bevel, 3)
    obj.data.materials.append(mat)
    move_to_collection(obj, collection)
    return tag(obj, root, part, mat.name)


def cylinder(name, root, collection, location, radius, depth, mat, part, vertices=32,
             rotation=(0, 0, 0), bevel=0.015):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth,
                                       location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    if bevel:
        apply_bevel(obj, bevel, 2)
    obj.data.materials.append(mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    move_to_collection(obj, collection)
    return tag(obj, root, part, mat.name)


def sphere(name, root, collection, location, scale, mat, part, segments=24, rings=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    move_to_collection(obj, collection)
    return tag(obj, root, part, mat.name)


def torus(name, root, collection, location, major, minor, mat, part, rotation=(0, 0, 0), segments=48):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                    major_segments=segments, minor_segments=10,
                                    location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    for face in obj.data.polygons:
        face.use_smooth = True
    move_to_collection(obj, collection)
    return tag(obj, root, part, mat.name)


def tube(name, root, collection, points, radius, mat, part, cyclic=False, resolution=2):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.resolution_u = resolution
    data.bevel_depth = radius
    data.bevel_resolution = 3
    spline = data.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for handle, point in zip(spline.bezier_points, points):
        handle.co = point
        handle.handle_left_type = "AUTO"
        handle.handle_right_type = "AUTO"
    spline.use_cyclic_u = cyclic
    obj = bpy.data.objects.new(name, data)
    collection.objects.link(obj)
    data.materials.append(mat)
    return tag(obj, root, part, mat.name)


def disc(name, root, collection, location, radius, mat, part, normal_y=True, depth=0.018):
    rotation = (math.pi / 2, 0, 0) if normal_y else (0, 0, 0)
    return cylinder(name, root, collection, location, radius, depth, mat, part, 32, rotation, 0.006)


def leaf(name, root, collection, location, scale, mat, part, rotation=(0, 0, 0)):
    verts = [(0, -1, 0), (0.62, -0.15, 0.05), (0, 1, 0.12), (-0.62, -0.15, 0.05)]
    faces = [(0, 1, 2, 3)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.location = location
    obj.scale = scale
    obj.rotation_euler = rotation
    mesh.materials.append(mat)
    return tag(obj, root, part, mat.name)


def bread_loaf(name, root, collection, location, scale=(0.25, 0.10, 0.09), rotation=(0, 0, 0)):
    loaf = sphere(name, root, collection, location, scale, MAT["bread"], "bread_loaf", 28, 18)
    loaf.rotation_euler = rotation
    # Scoring is modeled as pale inset strips so it survives GLB export.
    for index, offset in enumerate((-0.09, 0.0, 0.09)):
        score = box(f"{name}_score_{index:02}", root, collection,
                    (location[0] + offset, location[1] - scale[1] * 0.78, location[2] + scale[2] * 0.36),
                    (0.012, 0.006, scale[2] * 0.36), MAT["bread_light"], "bread_score", 0.007,
                    (0, 0.32, -0.40))
        score.rotation_euler.rotate(loaf.rotation_euler)
    return loaf


def build_delivery_bicycle():
    root, col = asset_root(
        "bakery_delivery_bicycle", "こむぎベーカリーの配達自転車", (-6.4, 0, 0),
        "朝いちばんのパンを運ぶ赤い自転車。前かごには配達表とまだ温かいバゲットが残る。",
    )
    # Wheels: separate tire, rim, hubs, spokes, valve and fender.
    for wheel_id, x in (("rear", -0.72), ("front", 0.72)):
        torus(f"bike_{wheel_id}_tire", root, col, (x, 0, 0.52), 0.46, 0.046,
              MAT["rubber"], "tire", (math.pi / 2, 0, 0), 64)
        torus(f"bike_{wheel_id}_rim", root, col, (x, 0, 0.52), 0.397, 0.014,
              MAT["iron_wear"], "wheel_rim", (math.pi / 2, 0, 0), 64)
        cylinder(f"bike_{wheel_id}_hub", root, col, (x, 0, 0.52), 0.055, 0.17,
                 MAT["brass"], "wheel_hub", 24, (math.pi / 2, 0, 0), 0.008)
        for index in range(16):
            angle = math.tau * index / 16 + (0.035 if wheel_id == "front" else 0)
            endpoint = (x + math.cos(angle) * 0.382, 0, 0.52 + math.sin(angle) * 0.382)
            tube(f"bike_{wheel_id}_spoke_{index:02}", root, col,
                 [(x, (-0.035 if index % 2 else 0.035), 0.52), endpoint], 0.0065,
                 MAT["iron_wear"], "wheel_spoke", resolution=1)
        tube(f"bike_{wheel_id}_fender", root, col,
             [(x - 0.41, 0, 0.60), (x - 0.25, 0, 0.91), (x, 0, 1.02),
              (x + 0.25, 0, 0.91), (x + 0.41, 0, 0.60)],
             0.025, MAT["red"], "fender")
        cylinder(f"bike_{wheel_id}_valve", root, col, (x, 0, 0.91), 0.009, 0.09,
                 MAT["brass"], "tire_valve", 12, (math.pi / 2, 0, 0), 0.002)

    # Diamond frame and realistic running gear.
    frame_points = {
        "seat": (-0.23, 0, 1.18), "crank": (-0.19, 0, 0.58),
        "head_low": (0.43, 0, 0.69), "head_high": (0.35, 0, 1.19),
        "rear": (-0.72, 0, 0.52), "front": (0.72, 0, 0.52),
    }
    for name, a, b in (
        ("seat_tube", "crank", "seat"), ("top_tube", "seat", "head_high"),
        ("down_tube", "head_high", "crank"), ("rear_stay_upper", "rear", "seat"),
        ("rear_stay_lower", "rear", "crank"), ("fork", "head_low", "front"),
        ("head_tube", "head_low", "head_high"),
    ):
        tube(f"bike_frame_{name}", root, col, [frame_points[a], frame_points[b]],
             0.033 if "stay" not in name else 0.021, MAT["red"], "frame_tube")
    disc("bike_chainring", root, col, (-0.19, -0.06, 0.58), 0.13, MAT["brass"], "chainring")
    disc("bike_rear_sprocket", root, col, (-0.72, -0.06, 0.52), 0.066, MAT["brass"], "sprocket")
    tube("bike_chain_upper", root, col, [(-0.29, -0.075, 0.68), (-0.72, -0.075, 0.585)], 0.007,
         MAT["ink"], "chain", resolution=1)
    tube("bike_chain_lower", root, col, [(-0.29, -0.075, 0.48), (-0.72, -0.075, 0.455)], 0.007,
         MAT["ink"], "chain", resolution=1)
    cylinder("bike_crank_axle", root, col, (-0.19, 0, 0.58), 0.025, 0.28,
             MAT["iron"], "crank", 18, (math.pi / 2, 0, 0), 0.004)
    for side, offset in (("left", 0.16), ("right", -0.16)):
        tube(f"bike_crank_{side}", root, col, [(-0.19, offset, 0.58), (-0.07, offset, 0.48)],
             0.014, MAT["iron_wear"], "crank")
        box(f"bike_pedal_{side}", root, col, (-0.04, offset, 0.46), (0.085, 0.035, 0.018),
            MAT["rubber"], "pedal", 0.01)

    tube("bike_handle_stem", root, col, [(0.35, 0, 1.19), (0.42, 0, 1.39), (0.53, 0, 1.43)],
         0.026, MAT["iron_wear"], "handle_stem")
    tube("bike_handlebar", root, col, [(0.53, -0.28, 1.43), (0.53, 0, 1.43), (0.53, 0.28, 1.43)],
         0.022, MAT["iron_wear"], "handlebar")
    for side, y in (("left", -0.31), ("right", 0.31)):
        cylinder(f"bike_grip_{side}", root, col, (0.53, y, 1.43), 0.035, 0.16,
                 MAT["leather"], "handle_grip", 20, (math.pi / 2, 0, 0), 0.008)
    sphere("bike_bell", root, col, (0.50, -0.17, 1.50), (0.07, 0.07, 0.045),
           MAT["brass_light"], "bell")
    tube("bike_brake_cable", root, col, [(0.50, -0.23, 1.44), (0.58, -0.18, 1.12), (0.72, -0.08, 0.69)],
         0.006, MAT["ink"], "brake_cable")
    tube("bike_seat_post", root, col, [(-0.23, 0, 1.14), (-0.28, 0, 1.37)],
         0.025, MAT["iron_wear"], "seat_post")
    box("bike_saddle", root, col, (-0.32, 0, 1.41), (0.18, 0.12, 0.045),
        MAT["leather"], "saddle", 0.055, (0, -0.09, 0))
    # Front delivery rack, strapped canvas bag, order sheet and four loaves.
    for x in (0.46, 0.98):
        tube(f"bike_basket_upright_{x}", root, col, [(x, -0.26, 0.73), (x, -0.26, 1.20),
             (x, 0.26, 1.20), (x, 0.26, 0.73)], 0.014, MAT["brass"], "basket_frame")
    for z in (0.78, 0.98, 1.18):
        tube(f"bike_basket_rail_{z}", root, col, [(0.46, -0.26, z), (0.98, -0.26, z),
             (0.98, 0.26, z), (0.46, 0.26, z)], 0.012, MAT["brass"], "basket_rail", True)
    box("bike_delivery_bag", root, col, (0.73, 0, 0.99), (0.22, 0.21, 0.23),
        MAT["canvas"], "delivery_bag", 0.035)
    tube("bike_bag_strap", root, col, [(0.56, -0.22, 1.17), (0.74, 0, 1.30), (0.90, 0.22, 1.17)],
         0.018, MAT["blue"], "bag_strap")
    for index, y in enumerate((-0.13, -0.04, 0.06, 0.15)):
        bread_loaf(f"bike_baguette_{index:02}", root, col, (0.72, y, 1.31 + index * 0.018),
                   (0.28, 0.055, 0.045), (0, -0.20 + index * 0.05, 0))
    box("bike_order_sheet", root, col, (0.99, -0.22, 1.12), (0.095, 0.008, 0.14),
        MAT["paper"], "delivery_manifest", 0.006, (0.12, 0, -0.12))
    box("bike_manifest_clip", root, col, (1.00, -0.235, 1.22), (0.03, 0.008, 0.025),
        MAT["brass"], "paper_clip", 0.005)
    # A handful of chips on forward-facing high-contact edges.
    for index, point in enumerate(((-0.67, -0.035, 0.94), (0.37, -0.035, 1.17), (0.51, -0.035, 1.36))):
        sphere(f"bike_paint_chip_{index:02}", root, col, point, (0.018, 0.006, 0.010),
               MAT["red_chip"], "paint_wear", 12, 8)
    return root


def build_bread_crate():
    root, col = asset_root(
        "bakery_bread_crate", "焼きたてパンの木箱", (-3.15, 0, 0),
        "返却印と小麦の焼印が重なる配達箱。布の下には午後便のパンがぎっしり。",
    )
    # Twelve individual boards, structural cleats and visible joinery.
    for side, y in (("front", -0.33), ("back", 0.33)):
        for row, z in enumerate((0.13, 0.31, 0.49)):
            board = box(f"crate_{side}_slat_{row:02}", root, col, (0, y, z),
                        (0.66, 0.035, 0.075), MAT["wood_light" if row == 1 else "wood"],
                        "wood_slat", 0.018)
            board.rotation_euler.y = (row - 1) * 0.006
    for side, x in (("left", -0.64), ("right", 0.64)):
        for row, z in enumerate((0.13, 0.31, 0.49)):
            box(f"crate_{side}_slat_{row:02}", root, col, (x, 0, z),
                (0.035, 0.30, 0.075), MAT["wood"], "wood_slat", 0.018)
    for index, x in enumerate((-0.56, 0.56)):
        for y in (-0.37, 0.37):
            box(f"crate_corner_post_{index}_{'f' if y < 0 else 'b'}", root, col, (x, y, 0.31),
                (0.055, 0.055, 0.30), MAT["wood_dark"], "corner_cleat", 0.014)
    for y in (-0.27, 0, 0.27):
        box(f"crate_floor_{y:+.2f}", root, col, (0, y, 0.055), (0.62, 0.11, 0.035),
            MAT["wood_dark"], "crate_floor", 0.012)
    for index, (x, y, z) in enumerate(((-0.56, -0.39, .47), (.56, -.39, .47),
                                        (-.56, .39, .47), (.56, .39, .47),
                                        (-.56, -.39, .14), (.56, -.39, .14))):
        sphere(f"crate_nail_{index:02}", root, col, (x, y, z), (0.020, 0.010, 0.020),
               MAT["iron"], "iron_nail", 12, 8)
    # Rope handles are actually looped through brass eyelets.
    for side, x in (("left", -0.69), ("right", 0.69)):
        for y in (-0.13, 0.13):
            torus(f"crate_{side}_eyelet_{y:+.2f}", root, col, (x, y, 0.36), 0.035, 0.009,
                  MAT["brass"], "rope_eyelet", (0, math.pi / 2, 0), 24)
        tube(f"crate_{side}_rope", root, col, [(x, -0.13, 0.36), (x + (-0.07 if x < 0 else 0.07), 0, 0.18),
             (x, 0.13, 0.36)], 0.018, MAT["canvas"], "rope_handle")
    # Linen drapes over the rear rim, while bread stays separately selectable.
    box("crate_flour_cloth", root, col, (0.02, 0.12, 0.65), (0.58, 0.31, 0.018),
        MAT["canvas"], "linen_cover", 0.025, (-0.08, 0.03, -0.025))
    for index, (x, y, z, rotation) in enumerate((
        (-0.36, -0.10, .65, -0.24), (-0.10, -.13, .72, .08), (.18, -.08, .66, -.10),
        (.40, .02, .71, .19), (-.22, .15, .69, .25), (.11, .16, .74, -.18),
    )):
        bread_loaf(f"crate_loaf_{index:02}", root, col, (x, y, z),
                   (0.24, 0.12, 0.10), (0, rotation, 0.04 * (-1) ** index))
    # Geometric wheat brand: stem plus six grains.
    box("crate_brand_stem", root, col, (0, -0.371, .34), (0.012, .006, .13),
        MAT["wood_dark"], "bakery_brand", .005, (0, 0, -.12))
    for index, z in enumerate((.27, .32, .37)):
        for side in (-1, 1):
            grain = sphere(f"crate_brand_grain_{index}_{side:+}", root, col,
                           (side * .04, -.379, z), (.036, .008, .021),
                           MAT["wood_dark"], "bakery_brand", 12, 8)
            grain.rotation_euler.y = side * .55
    box("crate_return_label", root, col, (.42, -.38, .20), (.12, .008, .055),
        MAT["paper"], "return_label", .008, (0, 0, .03))
    for index, point in enumerate(((-.44, -.374, .505), (.31, -.374, .144), (.62, .17, .48))):
        box(f"crate_worn_edge_{index:02}", root, col, point, (.08, .006, .010),
            MAT["wood_edge"], "wood_wear", .006, (0, 0, index * .12))
    for index, point in enumerate(((-.71, -.16, .04), (.65, -.26, .03), (.24, -.42, .03))):
        sphere(f"crate_crumb_{index:02}", root, col, point, (.018, .012, .009),
               MAT["bread_light"], "bread_crumb", 10, 6)
    return root


def build_mailbox():
    root, col = asset_root(
        "neighborhood_mailbox", "坂道の小さな郵便受け", (0, 0, 0),
        "住人同士の短い手紙を預かる郵便受け。青いリボンは今日お返事がある合図。",
    )
    # Cast post with stepped foot, collars and inspection plate.
    cylinder("mailbox_foot", root, col, (0, 0, .08), .34, .16, MAT["iron"], "cast_foot", 32, bevel=.018)
    cylinder("mailbox_base", root, col, (0, 0, .25), .23, .24, MAT["green"], "post_base", 32, bevel=.020)
    cylinder("mailbox_post", root, col, (0, 0, .83), .105, 1.05, MAT["green"], "post", 24, bevel=.016)
    for z, radius in ((.37, .16), (1.22, .17)):
        torus(f"mailbox_post_collar_{z}", root, col, (0, 0, z), radius, .028,
              MAT["brass"], "post_collar", segments=32)
    # Box, inset door, rain cap and hinge construction.
    box("mailbox_case", root, col, (0, 0, 1.53), (.46, .30, .36), MAT["green"], "mailbox_shell", .085)
    box("mailbox_rain_cap", root, col, (0, 0, 1.91), (.50, .34, .055), MAT["green"], "rain_cap", .050)
    box("mailbox_door", root, col, (0, -.323, 1.53), (.405, .026, .305), MAT["green"], "front_door", .055)
    box("mailbox_slot_frame", root, col, (0, -.358, 1.65), (.285, .018, .072), MAT["brass"], "mail_slot_frame", .022)
    box("mailbox_slot", root, col, (0, -.380, 1.65), (.235, .012, .022), MAT["ink"], "mail_slot", .012)
    for x in (-.28, .28):
        cylinder(f"mailbox_hinge_{x:+.2f}", root, col, (x, -.365, 1.82), .035, .19,
                 MAT["brass"], "door_hinge", 18, (math.pi / 2, 0, 0), .008)
    torus("mailbox_door_pull", root, col, (0, -.405, 1.40), .085, .016,
          MAT["brass_light"], "door_pull", (math.pi / 2, 0, 0), 32)
    box("mailbox_number_plate", root, col, (.27, -.365, 1.34), (.09, .018, .045),
        MAT["cream"], "house_number_plate", .018, (0, 0, -.03))
    # Simplified raised 7 mark, readable at game scale without text geometry.
    box("mailbox_number_7_top", root, col, (.27, -.389, 1.355), (.043, .008, .009),
        MAT["ink"], "house_number", .005)
    box("mailbox_number_7_stem", root, col, (.285, -.389, 1.327), (.009, .008, .034),
        MAT["ink"], "house_number", .005, (0, .0, -.25))
    # Two letters and a ribbon turn the object into a story, not just furniture.
    for index, (x, y, z, angle) in enumerate(((-.07, -.35, 1.78, -.04), (.10, -.36, 1.75, .08))):
        box(f"mailbox_letter_{index:02}", root, col, (x, y, z), (.16, .008, .10),
            MAT["paper"], "outgoing_letter", .008, (0, 0, angle))
        tube(f"mailbox_letter_fold_{index:02}", root, col,
             [(x - .15, y - .012, z + .08), (x, y - .014, z - .015), (x + .15, y - .012, z + .08)],
             .005, MAT["blue"], "envelope_fold", resolution=1)
    tube("mailbox_blue_ribbon", root, col, [(.35, -.34, 1.83), (.48, -.36, 1.70), (.38, -.35, 1.60)],
         .020, MAT["blue"], "reply_ribbon")
    leaf("mailbox_ribbon_tail_a", root, col, (.41, -.36, 1.59), (.05, .14, .05), MAT["blue"],
         "ribbon_tail", (math.pi / 2, .22, .2))
    leaf("mailbox_ribbon_tail_b", root, col, (.48, -.36, 1.60), (.05, .13, .05), MAT["blue"],
         "ribbon_tail", (math.pi / 2, -.18, -.2))
    # Real use: paint chips, lower scuff and a tiny inspection hatch.
    box("mailbox_inspection_hatch", root, col, (0, -.112, .72), (.065, .012, .13),
        MAT["iron_wear"], "inspection_hatch", .015)
    for index, (x, z) in enumerate(((-.42, 1.75), (.45, 1.44), (-.10, .34), (.08, .37))):
        sphere(f"mailbox_paint_chip_{index:02}", root, col, (x, -.31 if z > 1 else -.10, z),
               (.018, .008, .014), MAT["green_chip"], "paint_wear", 12, 8)
    return root


def build_streetlamp():
    root, col = asset_root(
        "story_streetlamp", "夕暮れの物語街灯", (3.25, 0, 0),
        "日が沈むと一番先に灯る鋳鉄の街灯。花かごと蔓は近所のみんなが世話している。",
    )
    # Architectural cast base, fluted shaft and service details.
    cylinder("lamp_foot", root, col, (0, 0, .09), .36, .18, MAT["iron"], "cast_base", 40, bevel=.020)
    cylinder("lamp_plinth", root, col, (0, 0, .28), .25, .24, MAT["iron"], "cast_base", 32, bevel=.026)
    cylinder("lamp_lower_post", root, col, (0, 0, 1.05), .115, 1.45, MAT["iron"], "lamp_post", 20, bevel=.015)
    cylinder("lamp_upper_post", root, col, (0, 0, 2.20), .075, .96, MAT["iron"], "lamp_post", 20, bevel=.012)
    for index, (z, major) in enumerate(((.39, .20), (1.65, .15), (2.63, .12))):
        torus(f"lamp_collar_{index:02}", root, col, (0, 0, z), major, .031,
              MAT["brass"] if index == 1 else MAT["iron_wear"], "decorative_collar", segments=36)
    # Six raised flutes on the lower post.
    for index in range(6):
        angle = math.tau * index / 6
        x, y = math.cos(angle) * .125, math.sin(angle) * .125
        cylinder(f"lamp_flute_{index:02}", root, col, (x, y, 1.03), .018, 1.16,
                 MAT["iron_wear"], "shaft_flute", 12, bevel=.004)
    box("lamp_service_hatch", root, col, (0, -.128, .72), (.09, .016, .15),
        MAT["iron_wear"], "service_hatch", .018)
    sphere("lamp_service_bolt", root, col, (0, -.150, .72), (.022, .008, .022),
           MAT["brass"], "service_bolt", 12, 8)
    # Crook arm with secondary brace and hanging lantern.
    tube("lamp_crook", root, col, [(0, 0, 2.60), (.08, 0, 2.98), (.40, 0, 3.18),
         (.76, 0, 3.06), (.82, 0, 2.82)], .055, MAT["iron"], "crook_arm")
    tube("lamp_arm_brace", root, col, [(.06, 0, 2.73), (.35, 0, 2.88), (.70, 0, 2.82)],
         .026, MAT["iron_wear"], "arm_brace")
    cylinder("lamp_hanger", root, col, (.82, 0, 2.73), .025, .20,
             MAT["brass"], "lantern_hanger", 18, bevel=.006)
    # Lantern uses individual cap, frames, glass panes and lower finial.
    box("lamp_lantern_cap", root, col, (.82, 0, 2.61), (.25, .25, .06),
        MAT["iron"], "lantern_cap", .055)
    cylinder("lamp_lantern_roof", root, col, (.82, 0, 2.72), .19, .14,
             MAT["iron"], "lantern_roof", 4, (0, 0, math.pi / 4), .025)
    for side, offset in (("front", -.16), ("back", .16)):
        box(f"lamp_glass_{side}", root, col, (.82, offset, 2.36), (.18, .018, .23),
            MAT["glass"], "frosted_glass", .018)
    for side, offset in (("left", -.18), ("right", .18)):
        box(f"lamp_glass_{side}", root, col, (.82 + offset, 0, 2.36), (.018, .15, .23),
            MAT["glass"], "frosted_glass", .018)
    for index, (x, y) in enumerate(((.61, -.18), (1.03, -.18), (.61, .18), (1.03, .18))):
        cylinder(f"lamp_frame_post_{index:02}", root, col, (x, y, 2.36), .018, .52,
                 MAT["iron"], "lantern_frame", 12, bevel=.004)
    box("lamp_lantern_floor", root, col, (.82, 0, 2.10), (.23, .22, .045),
        MAT["iron"], "lantern_floor", .030)
    sphere("lamp_finial", root, col, (.82, 0, 2.01), (.07, .07, .10),
           MAT["brass"], "lantern_finial", 20, 12)
    # Warm emitter in Blend/GLB and actual point light only for the preview scene.
    sphere("lamp_glowing_bulb", root, col, (.82, 0, 2.37), (.085, .085, .13),
           MAT["glass"], "lamp_bulb", 24, 16)
    # Hanging flower basket and maintained vine.
    tube("lamp_basket_chain_left", root, col, [(-.03, 0, 2.22), (-.28, 0, 1.83)],
         .010, MAT["iron_wear"], "basket_chain")
    tube("lamp_basket_chain_right", root, col, [(.03, 0, 2.22), (.28, 0, 1.83)],
         .010, MAT["iron_wear"], "basket_chain")
    torus("lamp_flower_basket_rim", root, col, (0, 0, 1.80), .30, .035,
          MAT["brass"], "flower_basket", segments=36)
    sphere("lamp_flower_basket", root, col, (0, 0, 1.70), (.28, .22, .16),
           MAT["wood_dark"], "flower_basket", 24, 14)
    for index, angle in enumerate((.1, 1.15, 2.15, 3.2, 4.25, 5.25)):
        x, y = math.cos(angle) * .22, math.sin(angle) * .16
        sphere(f"lamp_flower_{index:02}", root, col, (x, y, 1.82 + .05 * (index % 2)),
               (.075, .055, .055), MAT["red"] if index % 2 else MAT["cream"], "flower", 16, 10)
    vine_points = [(.11, .04, .45), (-.13, .03, .86), (.12, .02, 1.25), (-.09, .01, 1.64), (.08, 0, 2.00)]
    tube("lamp_climbing_vine", root, col, vine_points, .014, MAT["leaf"], "climbing_vine")
    for index, point in enumerate(vine_points[1:]):
        leaf(f"lamp_vine_leaf_{index:02}", root, col, (point[0] + .08 * (-1) ** index, point[1], point[2]),
             (.07, .13, .07), MAT["leaf"], "vine_leaf", (math.pi / 2, .15, (-1) ** index * .55))
    # Small high-contact silvering reads as actual use under a moving camera.
    for index, point in enumerate(((0, -.12, .42), (.08, -.07, 2.61), (.80, -.24, 2.62))):
        sphere(f"lamp_edge_wear_{index:02}", root, col, point, (.025, .008, .014),
               MAT["iron_wear"], "metal_wear", 12, 8)
    return root


def build_bench():
    root, col = asset_root(
        "canal_story_bench", "運河通りの待ち合わせベンチ", (6.45, 0, 0),
        "待ち合わせに使われる古いベンチ。忘れ物の赤いマフラーと飲みかけのココアがある。",
    )
    # Two complete cast-iron side frames, feet, arm scrolls and stretcher.
    for side, x in (("left", -.82), ("right", .82)):
        box(f"bench_{side}_foot_front", root, col, (x, -.34, .08), (.20, .12, .055),
            MAT["iron"], "cast_foot", .045)
        box(f"bench_{side}_foot_back", root, col, (x, .27, .08), (.20, .12, .055),
            MAT["iron"], "cast_foot", .045)
        tube(f"bench_{side}_front_leg", root, col, [(x, -.30, .10), (x, -.26, .52), (x, -.22, .68)],
             .055, MAT["iron"], "bench_leg")
        tube(f"bench_{side}_back_leg", root, col, [(x, .27, .10), (x, .20, .62), (x, .17, 1.36)],
             .055, MAT["iron"], "bench_leg")
        tube(f"bench_{side}_arm_scroll", root, col, [(x, -.25, .83), (x, -.46, .92),
             (x, -.43, 1.05), (x, -.29, 1.07), (x, -.22, .98)], .038,
             MAT["iron_wear"], "armrest_scroll")
        torus(f"bench_{side}_side_rosette", root, col, (x, .06, .75), .10, .026,
              MAT["brass"], "side_rosette", (math.pi / 2, 0, 0), 32)
    tube("bench_lower_stretcher", root, col, [(-.82, .18, .27), (.82, .18, .27)],
         .042, MAT["iron"], "lower_stretcher")
    # Every seat/back slat remains an individual board, with randomized wear.
    for index, y in enumerate((-.28, -.11, .06, .23)):
        board = box(f"bench_seat_slat_{index:02}", root, col, (0, y, .63 + index * .006),
                    (.83, .073, .055), MAT["wood_light" if index in (1, 3) else "wood"],
                    "seat_slat", .025)
        board.rotation_euler.x = -.012 * (index - 1.5)
    for index, z in enumerate((.82, 1.01, 1.20, 1.38)):
        board = box(f"bench_back_slat_{index:02}", root, col, (0, .17, z),
                    (.83, .050, .073), MAT["wood" if index % 2 else "wood_light"],
                    "back_slat", .025, (-.10, 0, 0))
        board.rotation_euler.y = .004 * (index - 1.5)
    for slat_type, ys_or_zs in (("seat", (-.28, -.11, .06, .23)), ("back", (.82, 1.01, 1.20, 1.38))):
        for index, value in enumerate(ys_or_zs):
            for side, x in (("l", -.73), ("r", .73)):
                location = (x, value, .69) if slat_type == "seat" else (x, .115, value)
                sphere(f"bench_{slat_type}_bolt_{index}_{side}", root, col, location,
                       (.026, .010, .026), MAT["brass"], "slat_bolt", 14, 8)
    # Brass dedication plaque has separate raised trim and tiny abstract marks.
    box("bench_dedication_plate", root, col, (0, .105, 1.015), (.21, .018, .075),
        MAT["brass"], "dedication_plaque", .018)
    for index, x in enumerate((-.12, -.06, 0, .06, .12)):
        box(f"bench_plaque_mark_{index:02}", root, col, (x, .082, 1.015), (.015, .006, .006),
            MAT["ink"], "plaque_engraving", .003, (0, 0, .22 * (-1) ** index))
    # Forgotten scarf: three layered cloth pieces and modeled fringe.
    box("bench_scarf_fold", root, col, (-.34, -.07, .73), (.27, .13, .025),
        MAT["scarf"], "forgotten_scarf", .035, (.04, -.15, .08))
    leaf("bench_scarf_tail_left", root, col, (-.55, -.18, .58), (.14, .31, .12), MAT["scarf"],
         "scarf_tail", (math.pi / 2, .30, -.20))
    leaf("bench_scarf_tail_right", root, col, (-.24, -.24, .58), (.12, .28, .12), MAT["scarf"],
         "scarf_tail", (math.pi / 2, -.26, .15))
    for index in range(8):
        x = -.64 + index * .025
        tube(f"bench_scarf_fringe_{index:02}", root, col,
             [(x, -.35, .50), (x + .008 * (-1) ** index, -.38, .43)], .006,
             MAT["scarf"], "scarf_fringe", resolution=1)
    # Cup is built from nested parts and has a visible cocoa surface.
    cylinder("bench_cup_body", root, col, (.48, -.11, .81), .095, .23,
             MAT["cream"], "takeaway_cup", 32, bevel=.012)
    torus("bench_cup_rim", root, col, (.48, -.11, .935), .099, .012,
          MAT["brass"], "cup_rim", segments=32)
    disc("bench_cocoa_surface", root, col, (.48, -.11, .939), .083, MAT["coffee"], "cocoa_surface", False, .006)
    tube("bench_cup_handle", root, col, [(.57, -.11, .88), (.68, -.11, .88), (.67, -.11, .78),
         (.57, -.11, .78)], .018, MAT["cream"], "cup_handle")
    sphere("bench_marshmallow", root, col, (.46, -.12, .952), (.035, .035, .018),
           MAT["paper"], "marshmallow", 16, 10)
    # Sunwear strips and fallen leaves provide scale and ground contact.
    for index, point in enumerate(((-.62, -.355, .69), (.14, -.185, .69), (.55, .11, 1.39))):
        box(f"bench_wood_wear_{index:02}", root, col, point, (.09, .008, .010),
            MAT["wood_edge"], "wood_wear", .005, (0, 0, .05 * index))
    for index, (x, y, angle) in enumerate(((-.60, -.50, .2), (.68, .42, -1.0), (.28, -.47, 1.2))):
        leaf(f"bench_fallen_leaf_{index:02}", root, col, (x, y, .015), (.09, .15, .05),
             MAT["leaf_dry"], "fallen_leaf", (0, 0, angle))
    return root


def select_roots(roots):
    bpy.ops.object.select_all(action="DESELECT")
    for root in roots:
        root.select_set(True)
        for child in root.children_recursive:
            child.select_set(True)
    bpy.context.view_layer.objects.active = roots[0]


def export_glb(roots):
    select_roots(roots)
    bpy.ops.export_scene.gltf(
        filepath=str(MODEL_DIR / "hero_props.glb"),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_extras=True,
        export_materials="EXPORT",
    )


def export_individual_glbs(roots):
    """Provide an origin-clean streaming boundary for each district prop.

    The combined GLB remains the art-review/source-of-truth pack.  Runtime code
    can instead lazy-load one object without paying for all 306 editable parts.
    """
    prop_dir = MODEL_DIR / "hero_props"
    prop_dir.mkdir(parents=True, exist_ok=True)
    for root in roots:
        original_location = root.location.copy()
        root.location = (0, 0, 0)
        select_roots([root])
        bpy.ops.export_scene.gltf(
            filepath=str(prop_dir / f"{root['asset_id']}.glb"),
            export_format="GLB",
            use_selection=True,
            export_yup=True,
            export_apply=False,
            export_extras=True,
            export_materials="EXPORT",
        )
        root.location = original_location


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def setup_preview():
    ground_mat = pbr("HP Preview Cobblestone", "#c8bda9", .91, procedural_grain=True)
    bpy.ops.mesh.primitive_plane_add(size=22, location=(0, 0, -.012))
    ground = bpy.context.object
    ground.name = "PREVIEW_Ground_NotExported"
    ground.data.materials.append(ground_mat)
    # Subtle stone seams give a sense of scale and make contact shadows legible.
    seam_mat = pbr("HP Preview Stone Seam", "#756e65", .96)
    for x in range(-8, 9):
        tube(f"PREVIEW_Seam_X_{x:+03}", None, bpy.context.scene.collection,
             [(x, -2.6, .002), (x, 2.6, .002)], .008, seam_mat, "preview", resolution=1)
    for y in (-2.0, -1.0, 0, 1.0, 2.0):
        tube(f"PREVIEW_Seam_Y_{y:+03}", None, bpy.context.scene.collection,
             [(-8.4, y, .002), (8.4, y, .002)], .008, seam_mat, "preview", resolution=1)
    # A nearly frontal gallery view avoids making the close bench dominate the
    # bicycle and keeps the complete silhouettes of all five assets in frame.
    bpy.ops.object.camera_add(location=(0.0, -17.0, 8.0))
    camera = bpy.context.object
    camera.name = "PREVIEW_Camera"
    camera.data.lens = 42
    look_at(camera, (0, 0, 1.15))
    bpy.context.scene.camera = camera
    for name, location, energy, size, color in (
        ("PREVIEW_Key", (-5.0, -6.0, 10.0), 1250, 5.5, (1.0, .83, .68)),
        ("PREVIEW_Fill", (8.0, -1.0, 6.0), 780, 5.0, (.66, .81, 1.0)),
        ("PREVIEW_Rim", (0.0, 7.0, 7.5), 960, 4.0, (1.0, .68, .44)),
    ):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = name
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.data.color = color
        look_at(light, (0, 0, 1.1))
    bpy.ops.object.light_add(type="POINT", location=(4.07, 0, 2.37))
    practical = bpy.context.object
    practical.name = "PREVIEW_LampPractical"
    practical.data.energy = 46
    practical.data.color = (1.0, .48, .16)
    practical.data.shadow_soft_size = .55
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 900
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(PREVIEW_DIR / "hero_props.png")
    scene.world.color = (.055, .075, .085)
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.camera.data.dof.use_dof = True
    scene.camera.data.dof.focus_object = bpy.data.objects.get("neighborhood_mailbox")
    scene.camera.data.dof.aperture_fstop = 8.0


def main():
    reset_scene()
    make_materials()
    roots = [
        build_delivery_bicycle(),
        build_bread_crate(),
        build_mailbox(),
        build_streetlamp(),
        build_bench(),
    ]
    export_glb(roots)
    export_individual_glbs(roots)
    setup_preview()
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_DIR / "hero_props.blend"))
    bpy.ops.render.render(write_still=True)
    print(f"Hero props generated: {MODEL_DIR / 'hero_props.glb'}")
    print(f"Editable source: {BLEND_DIR / 'hero_props.blend'}")
    print(f"Preview: {PREVIEW_DIR / 'hero_props.png'}")


if __name__ == "__main__":
    main()
