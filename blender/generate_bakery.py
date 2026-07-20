"""Generate the flagship Komugi Bakery as one production-ready GLB asset.

The building is authored at real-world scale and from all four sides.  Every
construction or storytelling element remains a named, editable object with
semantic glTF extras so runtime code can replace, hide, or animate individual
details without reopening Blender.

Run with Blender 5.2:
  blender --background --factory-startup --python blender/generate_bakery.py -- <project-root>
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


ROOT = Path(sys.argv[sys.argv.index("--") + 1]).resolve() if "--" in sys.argv else Path.cwd()
MODEL_PATH = ROOT / "public" / "models" / "komugi_bakery.glb"
BLEND_PATH = ROOT / "blender" / "output" / "komugi_bakery.blend"
PREVIEW_PATH = ROOT / "blender" / "previews" / "komugi_bakery.png"
REPORT_PATH = ROOT / "blender" / "output" / "komugi_bakery_report.json"
for folder in (MODEL_PATH.parent, BLEND_PATH.parent, PREVIEW_PATH.parent):
    folder.mkdir(parents=True, exist_ok=True)


def srgb(hex_color: str, alpha: float = 1.0):
    value = hex_color.removeprefix("#")
    channels = [int(value[index:index + 2], 16) / 255.0 for index in (0, 2, 4)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + .055) / 1.055) ** 2.4 for c in channels]
    return (*linear, alpha)


def reset_scene():
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete(use_global=False)
    for collection in list(bpy.data.collections):
        if collection.name != "Collection":
            bpy.data.collections.remove(collection)
    for blocks in (bpy.data.meshes, bpy.data.curves, bpy.data.materials,
                   bpy.data.cameras, bpy.data.lights):
        for block in list(blocks):
            blocks.remove(block)


def pbr(name, color, roughness=.6, metallic=0.0, coat=0.0, alpha=1.0,
        transmission=0.0, grain=False):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.diffuse_color = srgb(color, alpha)
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = srgb(color, alpha)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    if shader.inputs.get("Coat Weight"):
        shader.inputs["Coat Weight"].default_value = coat
        shader.inputs["Coat Roughness"].default_value = .24
    if shader.inputs.get("Alpha"):
        shader.inputs["Alpha"].default_value = alpha
    transmission_input = shader.inputs.get("Transmission Weight") or shader.inputs.get("Transmission")
    if transmission_input:
        transmission_input.default_value = transmission
    if alpha < 1.0:
        mat.surface_render_method = "DITHERED"
        mat.use_transparency_overlap = False
    if grain:
        # Procedural grain is useful in the editable .blend.  Portable glTF
        # character is supplied by modeled boards, seams, wear and relief.
        noise = mat.node_tree.nodes.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 9.0
        noise.inputs["Detail"].default_value = 3.0
        noise.inputs["Roughness"].default_value = .72
        bump = mat.node_tree.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = .11
        bump.inputs["Distance"].default_value = .028
        mat.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
        mat.node_tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    mat["material_role"] = name
    return mat


MAT = {}


def make_materials():
    MAT.update({
        "stucco": pbr("KB Cream Lime Stucco", "#e5d5b6", .86, grain=True),
        "stucco_aged": pbr("KB Aged Lime Stucco", "#baa98c", .94, grain=True),
        "wood": pbr("KB Honey Timber", "#a76734", .62, coat=.035, grain=True),
        "wood_dark": pbr("KB Dark End Grain", "#543425", .74, grain=True),
        "red": pbr("KB Bakery Red Canvas", "#a94237", .70, grain=True),
        "roof": pbr("KB Weathered Terracotta", "#8e4b37", .84, grain=True),
        "metal": pbr("KB Charcoal Iron", "#273131", .39, .74, .045),
        "brass": pbr("KB Aged Brass", "#b38343", .34, .72, .12),
        "glass": pbr("KB Old Wavy Glass", "#bcd6d2", .16, alpha=.34, transmission=.16),
        "bread": pbr("KB Baked Bread", "#c87931", .78, grain=True),
        "flour": pbr("KB Flour Ceramic", "#f0e6cc", .82),
        "sage": pbr("KB Utility Sage", "#668074", .54, .30, .06),
    })


def move_to_collection(obj, collection):
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)


def tag(obj, root, part, material_role=None, detail_tier=None):
    if root is not None:
        obj.parent = root
        obj["asset_id"] = "komugi_bakery"
    obj["part"] = part
    if material_role:
        obj["material_role"] = material_role
    if detail_tier:
        obj["detail_tier"] = detail_tier
    else:
        micro = ("bolt", "nail", "grain", "chip", "streak", "crumb", "score", "seam", "wear", "hinge")
        secondary = ("frame", "trim", "handle", "gutter", "pipe", "shelf", "mullion", "bracket", "rail")
        obj["detail_tier"] = (
            "micro" if any(token in part for token in micro)
            else "secondary" if any(token in part for token in secondary)
            else "primary"
        )
    return obj


def apply_bevel(obj, width=.025, segments=3):
    if not width:
        return
    modifier = obj.modifiers.new("Hand-softened edge", "BEVEL")
    modifier.width = width
    modifier.segments = segments
    modifier.limit_method = "ANGLE"
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.select_set(False)
    # Very thin flour marks and repair stitches can collapse onto one another
    # at aggressive ratios.  Remove any zero-area/invalid remnants before glTF
    # export so the delivery mesh reimports without validator warnings.
    obj.data.update(calc_edges=True)
    # Validation can reveal another duplicate after removing the first one on
    # a highly disconnected merged mesh, so iterate to a stable clean result.
    for _ in range(4):
        if not obj.data.validate(verbose=False, clean_customdata=True):
            break
    obj.data.update(calc_edges=True)


def box(name, root, collection, location, scale, mat, part, bevel=.025, rotation=(0, 0, 0), tier=None):
    bpy.ops.mesh.primitive_cube_add(location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    apply_bevel(obj, bevel, 3)
    obj.data.materials.append(mat)
    move_to_collection(obj, collection)
    return tag(obj, root, part, mat.name, tier)


def cylinder(name, root, collection, location, radius, depth, mat, part, vertices=32,
             rotation=(0, 0, 0), bevel=.012, tier=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth,
                                       location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    apply_bevel(obj, bevel, 2)
    obj.data.materials.append(mat)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    move_to_collection(obj, collection)
    return tag(obj, root, part, mat.name, tier)


def sphere(name, root, collection, location, scale, mat, part, segments=20, rings=12, tier=None):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segments, ring_count=rings, location=location)
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    move_to_collection(obj, collection)
    return tag(obj, root, part, mat.name, tier)


def torus(name, root, collection, location, major, minor, mat, part,
          rotation=(0, 0, 0), segments=36, tier=None):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor,
                                    major_segments=segments, minor_segments=8,
                                    location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(mat)
    move_to_collection(obj, collection)
    return tag(obj, root, part, mat.name, tier)


def tube(name, root, collection, points, radius, mat, part, resolution=2, tier=None):
    curve = bpy.data.curves.new(name + "_curve", "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = resolution
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    spline = curve.splines.new("BEZIER")
    spline.bezier_points.add(len(points) - 1)
    for control, point in zip(spline.bezier_points, points):
        control.co = point
        control.handle_left_type = "AUTO"
        control.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(name, curve)
    collection.objects.link(obj)
    obj.data.materials.append(mat)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj.select_set(False)
    return tag(obj, root, part, mat.name, tier)


def gable_prism(name, root, collection, y, thickness, mat, part):
    x0, x1, base, peak = -4.50, 4.50, 4.22, 5.92
    y0, y1 = y - thickness / 2, y + thickness / 2
    vertices = [(x0, y0, base), (x1, y0, base), (0, y0, peak),
                (x0, y1, base), (x1, y1, base), (0, y1, peak)]
    faces = [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    collection.objects.link(obj)
    obj.data.materials.append(mat)
    apply_bevel(obj, .018, 2)
    return tag(obj, root, part, mat.name, "primary")


def disc(name, root, collection, location, radius, mat, part, rotation=(math.pi / 2, 0, 0), tier="micro"):
    return cylinder(name, root, collection, location, radius, .018, mat, part, 24, rotation, .004, tier)


def bread_loaf(name, root, collection, location, scale=(.27, .16, .13), rotation=(0, 0, 0)):
    loaf = sphere(name, root, collection, location, scale, MAT["bread"], "bread_loaf", 20, 12, "secondary")
    loaf.rotation_euler = rotation
    # Three flour-scored ridges remain separable for close-up merchandising.
    for index in (-1, 0, 1):
        score = box(f"{name}_score_{index:+02}", root, collection,
                    (location[0] + index * scale[0] * .42, location[1] - scale[1] * .84,
                     location[2] + scale[2] * .34),
                    (scale[0] * .055, scale[1] * .035, scale[2] * .44),
                    MAT["flour"], "bread_score", .008, (math.pi / 2, .34, 0), "micro")
        score.rotation_euler.z = rotation[2]
    return loaf


def root_and_collection():
    collection = bpy.data.collections.new("KB_komugi_bakery")
    bpy.context.scene.collection.children.link(collection)
    root = bpy.data.objects.new("komugi_bakery", None)
    collection.objects.link(root)
    root.empty_display_type = "CUBE"
    root.empty_display_size = .5
    root["asset"] = "hero_building"
    root["asset_id"] = "komugi_bakery"
    root["building"] = "hero"
    root["display_name"] = "こむぎパン店"
    root["story"] = "祖母の窯を継いだこむぎが毎朝パンを焼く町角の旗艦店。裏の搬入口、粉の跡、補修した庇が一日の仕事と長い年月を語る。"
    root["units"] = "meters"
    root["grounded_origin"] = True
    root["front_axis"] = "-Y"
    root["runtime_merge_policy"] = "merge only static micro-parts sharing material"
    root["mobile_lod_policy"] = "omit micro detail below 100px building height"
    return root, collection


def build_shell(root, col):
    # Foundation and store-front wall pieces deliberately leave real apertures.
    box("KB_foundation_plinth", root, col, (0, 0, .14), (4.65, 3.18, .14),
        MAT["stucco_aged"], "foundation_plinth", .035)
    box("KB_interior_floor", root, col, (0, -.02, .29), (4.25, 2.78, .08),
        MAT["wood_dark"], "interior_floor", .025)
    for index, x in enumerate((-3.70, -2.96, -2.22, -1.48, -.74, 0, .74, 1.48, 2.22, 2.96, 3.70)):
        box(f"KB_floor_board_{index:02}", root, col, (x, -.05, .385), (.335, 2.68, .012),
            MAT["wood" if index % 3 else "wood_dark"], "floor_board_grain", .006, tier="micro")

    # Front: wide bakery window left, glazed customer door right.
    box("KB_front_knee_wall", root, col, (-1.05, -3.03, .79), (3.18, .18, .44),
        MAT["stucco"], "front_stucco_wall", .035)
    box("KB_front_top_wall", root, col, (0, -3.03, 3.86), (4.50, .18, .36),
        MAT["stucco"], "front_stucco_wall", .035)
    for name, x, sx in (("left_corner", -4.28, .22), ("window_door_divider", 2.18, .19),
                        ("right_corner", 4.28, .22)):
        box(f"KB_front_{name}", root, col, (x, -3.03, 2.16), (sx, .18, 1.34),
            MAT["stucco"], "front_stucco_pier", .035)

    # Left side: one working-room window between solid bays.
    for name, y, sy in (("front_bay", -2.30, .70), ("middle_bay", .15, .52), ("rear_bay", 2.27, .73)):
        box(f"KB_left_wall_{name}", root, col, (-4.48, y, 2.16), (.18, sy, 1.86),
            MAT["stucco"], "left_stucco_wall", .035)
    box("KB_left_window_sill_wall", root, col, (-4.48, -1.08, .83), (.18, .53, .53),
        MAT["stucco"], "left_stucco_wall", .035)
    box("KB_left_window_head_wall", root, col, (-4.48, -1.08, 3.49), (.18, .53, .53),
        MAT["stucco"], "left_stucco_wall", .035)
    box("KB_left_rear_sill_wall", root, col, (-4.48, 1.20, .89), (.18, .52, .59),
        MAT["stucco"], "left_stucco_wall", .035)
    box("KB_left_rear_head_wall", root, col, (-4.48, 1.20, 3.51), (.18, .52, .51),
        MAT["stucco"], "left_stucco_wall", .035)

    # Right side is the oven/service wall; masonry panels have timber control joints.
    box("KB_right_wall", root, col, (4.48, 0, 2.16), (.18, 3.0, 1.86),
        MAT["stucco"], "right_stucco_wall", .035)
    for index, y in enumerate((-2.0, 0, 2.0)):
        box(f"KB_right_timber_joint_{index:02}", root, col, (4.675, y, 2.25), (.055, .07, 1.72),
            MAT["wood"], "timber_wall_trim", .018)

    # Rear: loading door left, workroom window right, genuine gaps in shell.
    box("KB_rear_top_wall", root, col, (0, 3.03, 3.72), (4.50, .18, .50),
        MAT["stucco"], "rear_stucco_wall", .035)
    box("KB_rear_left_corner", root, col, (-4.27, 3.03, 2.0), (.23, .18, 1.22),
        MAT["stucco"], "rear_stucco_wall", .035)
    box("KB_rear_door_window_pier", root, col, (-1.30, 3.03, 2.0), (.22, .18, 1.22),
        MAT["stucco"], "rear_stucco_wall", .035)
    box("KB_rear_right_corner", root, col, (4.27, 3.03, 2.0), (.23, .18, 1.22),
        MAT["stucco"], "rear_stucco_wall", .035)
    box("KB_rear_window_knee", root, col, (1.48, 3.03, .82), (2.55, .18, .42),
        MAT["stucco"], "rear_stucco_wall", .035)
    box("KB_rear_window_side_fill", root, col, (3.50, 3.03, 2.18), (.55, .18, .94),
        MAT["stucco"], "rear_stucco_wall", .035)

    gable_prism("KB_front_gable", root, col, -3.03, .34, MAT["stucco"], "front_gable")
    gable_prism("KB_rear_gable", root, col, 3.03, .34, MAT["stucco"], "rear_gable")

    # Honest timber skeleton: corner posts, ring beams, gable rafters and pegs.
    for corner, x, y in (("front_left", -4.40, -3.17), ("front_right", 4.40, -3.17),
                         ("rear_left", -4.40, 3.17), ("rear_right", 4.40, 3.17)):
        box(f"KB_post_{corner}", root, col, (x, y, 2.20), (.115, .115, 2.03),
            MAT["wood"], "structural_timber_post", .025)
        for z in (.48, 3.96):
            cylinder(f"KB_post_peg_{corner}_{z:.2f}", root, col,
                     (x, y - .125 if y < 0 else y + .125, z), .032, .035,
                     MAT["wood_dark"], "timber_peg", 16, (math.pi / 2, 0, 0), .005, "micro")
    for side, y in (("front", -3.17), ("rear", 3.17)):
        box(f"KB_ring_beam_{side}", root, col, (0, y, 4.18), (4.52, .115, .12),
            MAT["wood"], "structural_ring_beam", .025)
    for side, x in (("left", -4.62), ("right", 4.62)):
        box(f"KB_ring_beam_{side}", root, col, (x, 0, 4.18), (.115, 3.18, .12),
            MAT["wood"], "structural_ring_beam", .025)
    slope_angle = math.atan2(1.70, 4.50)
    for side, y in (("front", -3.22), ("rear", 3.22)):
        box(f"KB_gable_rafter_{side}_left", root, col, (-2.25, y, 5.07), (2.42, .095, .09),
            MAT["wood"], "gable_rafter", .022, (0, -slope_angle, 0))
        box(f"KB_gable_rafter_{side}_right", root, col, (2.25, y, 5.07), (2.42, .095, .09),
            MAT["wood"], "gable_rafter", .022, (0, slope_angle, 0))
        box(f"KB_gable_tie_{side}", root, col, (0, y, 4.58), (2.20, .08, .08),
            MAT["wood_dark"], "gable_tie_beam", .02)


def framed_window(root, col, prefix, center, size, orientation="front", mullions=2):
    x, y, z = center
    width, height = size
    is_side = orientation == "side"
    glass_scale = (.025, width / 2 - .07, height / 2 - .08) if is_side else (width / 2 - .07, .025, height / 2 - .08)
    glass = box(f"{prefix}_glass", root, col, center, glass_scale, MAT["glass"],
                "window_glass", .012, tier="primary")
    # Frames lie just outside the glass and give a true construction hierarchy.
    horizontal_scale = (.055, width / 2, .055) if is_side else (width / 2, .055, .055)
    vertical_scale = (.055, .055, height / 2) if is_side else (.055, .055, height / 2)
    for side, offset in (("lower", -height / 2), ("upper", height / 2)):
        loc = (x, y, z + offset)
        box(f"{prefix}_{side}_frame", root, col, loc, horizontal_scale, MAT["wood"],
            "window_frame", .018)
    for side, offset in (("left", -width / 2), ("right", width / 2)):
        loc = (x, y + offset, z) if is_side else (x + offset, y, z)
        box(f"{prefix}_{side}_frame", root, col, loc, vertical_scale, MAT["wood"],
            "window_frame", .018)
    for index in range(1, mullions + 1):
        offset = -width / 2 + width * index / (mullions + 1)
        loc = (x, y + offset, z) if is_side else (x + offset, y, z)
        box(f"{prefix}_mullion_{index:02}", root, col, loc, vertical_scale, MAT["wood"],
            "window_mullion", .014)
    # One horizontal rail at human eye height.
    box(f"{prefix}_mid_rail", root, col, (x, y, z + .16), horizontal_scale,
        MAT["wood"], "window_frame", .014)
    return glass


def build_facade(root, col):
    framed_window(root, col, "KB_storefront", (-1.06, -3.245, 2.35), (5.92, 2.38), "front", 3)
    box("KB_storefront_sill", root, col, (-1.06, -3.29, 1.18), (3.08, .14, .12),
        MAT["wood_dark"], "window_sill", .03)

    # Customer door: frame, lower panel, glass, three rails, hardware and stone step.
    box("KB_customer_door", root, col, (3.23, -3.24, 1.83), (.78, .075, 1.48),
        MAT["wood"], "customer_door", .035)
    box("KB_customer_door_glass", root, col, (3.23, -3.325, 2.22), (.57, .025, .72),
        MAT["glass"], "door_glass", .012)
    box("KB_customer_door_lower_panel", root, col, (3.23, -3.335, .86), (.59, .028, .38),
        MAT["wood_dark"], "door_lower_panel", .026)
    for z in (.45, 1.28, 2.97):
        box(f"KB_customer_door_rail_{z:.2f}", root, col, (3.23, -3.35, z), (.68, .045, .055),
            MAT["wood_dark"], "door_frame", .014)
    cylinder("KB_door_handle", root, col, (3.75, -3.43, 1.66), .045, .24,
             MAT["brass"], "door_handle", 20, (math.pi / 2, 0, 0), .008)
    box("KB_door_kick_plate", root, col, (3.23, -3.42, .62), (.49, .02, .12),
        MAT["brass"], "door_kick_plate", .01)
    box("KB_front_step", root, col, (3.23, -3.53, .24), (.98, .46, .13),
        MAT["stucco_aged"], "customer_step", .035)
    box("KB_front_welcome_mat", root, col, (3.23, -3.88, .385), (.68, .31, .018),
        MAT["red"], "welcome_mat", .025)

    # Red striped awning with structure, valance and individual scallops.
    awning_angle = .34
    box("KB_awning_main", root, col, (-1.06, -3.64, 3.38), (3.28, .67, .055),
        MAT["red"], "awning_canvas", .026, (awning_angle, 0, 0))
    for index, x in enumerate((-3.68, -2.37, -1.06, .25, 1.56)):
        box(f"KB_awning_cream_stripe_{index:02}", root, col, (x, -3.662, 3.455), (.30, .672, .011),
            MAT["flour"], "awning_stripe", .01, (awning_angle, 0, 0), "secondary")
    box("KB_awning_valance", root, col, (-1.06, -4.28, 3.04), (3.28, .035, .19),
        MAT["red"], "awning_valance", .018)
    for index in range(13):
        x = -4.07 + index * .502
        sphere(f"KB_awning_scallop_{index:02}", root, col, (x, -4.31, 2.87), (.235, .04, .15),
               MAT["red"], "awning_scallop", 16, 10, "secondary")
    for side, x in (("left", -4.18), ("right", 2.06)):
        tube(f"KB_awning_bracket_{side}", root, col,
             [(x, -3.24, 3.51), (x, -3.92, 3.09), (x, -3.25, 2.88)], .027,
             MAT["metal"], "awning_bracket", 1)

    # Hand-built fascia sign and raised roman lettering.
    box("KB_shop_sign_board", root, col, (-.74, -3.315, 4.28), (2.75, .105, .34),
        MAT["wood"], "shop_sign_board", .065)
    box("KB_shop_sign_inset", root, col, (-.74, -3.435, 4.28), (2.56, .025, .22),
        MAT["flour"], "shop_sign_inset", .035)
    bpy.ops.object.text_add(location=(-2.62, -3.476, 4.17), rotation=(math.pi / 2, 0, 0))
    text_obj = bpy.context.object
    text_obj.name = "KB_shop_sign_letters_KOMUGI"
    text_obj.data.body = "KOMUGI BAKERY"
    text_obj.data.align_x = "LEFT"
    text_obj.data.size = .36
    text_obj.data.extrude = .018
    text_obj.data.bevel_depth = .006
    text_obj.data.materials.append(MAT["red"])
    move_to_collection(text_obj, col)
    bpy.context.view_layer.objects.active = text_obj
    text_obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    text_obj.select_set(False)
    tag(text_obj, root, "raised_shop_lettering", MAT["red"].name, "secondary")

    # Hanging bread emblem balances the customer door and reads from the street corner.
    tube("KB_hanging_sign_bracket", root, col,
         [(3.92, -3.30, 4.05), (4.30, -3.30, 4.18), (4.30, -3.30, 3.72)], .035,
         MAT["metal"], "hanging_sign_bracket", 1)
    disc("KB_hanging_sign_disc", root, col, (4.30, -3.43, 3.50), .32,
         MAT["wood"], "hanging_sign", (math.pi / 2, 0, 0), "secondary")
    sphere("KB_hanging_sign_bread", root, col, (4.30, -3.46, 3.50), (.20, .025, .13),
           MAT["bread"], "bread_emblem", 18, 10, "secondary")


def build_roof_and_drainage(root, col):
    angle = math.atan2(1.34, 3.65)
    slope_half = math.sqrt(3.65 ** 2 + 1.34 ** 2) / 2
    box("KB_roof_front_plane", root, col, (0, -1.825, 5.27), (4.82, slope_half, .115),
        MAT["roof"], "gable_roof_plane", .035, (angle, 0, 0))
    box("KB_roof_rear_plane", root, col, (0, 1.825, 5.27), (4.82, slope_half, .115),
        MAT["roof"], "gable_roof_plane", .035, (-angle, 0, 0))
    # Honey-toned soffits close the deep overhangs and keep front/rear three-
    # quarter views from reading as an accidental dark hole under the roof.
    box("KB_front_eave_soffit", root, col, (0, -3.34, 4.72), (4.70, .34, .045),
        MAT["wood_dark"], "timber_eave_soffit", .022, (angle, 0, 0))
    box("KB_rear_eave_soffit", root, col, (0, 3.34, 4.72), (4.70, .34, .045),
        MAT["wood_dark"], "timber_eave_soffit", .022, (-angle, 0, 0))
    # Tile rows and offset vertical joints create scale without a costly texture dependency.
    for side, sign in (("front", -1), ("rear", 1)):
        for row in range(1, 8):
            distance = row * 3.65 / 8
            y = sign * distance
            z = 5.94 - distance * (1.34 / 3.65) + .105
            cylinder(f"KB_roof_{side}_tile_row_{row:02}", root, col, (0, y, z), .026, 9.55,
                     MAT["roof"], "roof_tile_seam", 12, (0, math.pi / 2, 0), .004, "micro")
        for column, x in enumerate((-4.1, -3.1, -2.1, -1.1, -.1, .9, 1.9, 2.9, 3.9)):
            tube(f"KB_roof_{side}_vertical_joint_{column:02}", root, col,
                 [(x, sign * .12, 5.94), (x, sign * 3.55, 4.69)], .014,
                 MAT["stucco_aged"], "roof_tile_joint", 1, "micro")
    cylinder("KB_roof_ridge", root, col, (0, 0, 5.99), .13, 9.72,
             MAT["roof"], "ridge_tile", 24, (0, math.pi / 2, 0), .012)
    for index, x in enumerate((-4.2, -3.0, -1.8, -.6, .6, 1.8, 3.0, 4.2)):
        torus(f"KB_ridge_overlap_{index:02}", root, col, (x, 0, 5.99), .135, .018,
              MAT["stucco_aged"], "ridge_tile_seam", (0, math.pi / 2, 0), 20, "micro")

    # Chimney in four serviceable pieces, with soot-darkened cap.
    box("KB_chimney_stack", root, col, (2.92, 1.00, 5.78), (.34, .34, .88),
        MAT["stucco_aged"], "chimney_stack", .055)
    box("KB_chimney_cap", root, col, (2.92, 1.00, 6.68), (.44, .44, .10),
        MAT["roof"], "chimney_cap", .045)
    cylinder("KB_chimney_flue", root, col, (2.92, 1.00, 6.89), .16, .35,
             MAT["metal"], "chimney_flue", 24, bevel=.014)
    cylinder("KB_chimney_rain_hat", root, col, (2.92, 1.00, 7.10), .27, .08,
             MAT["metal"], "chimney_rain_hat", 24, bevel=.018)

    # Full rain-water path: half-round gutters, end caps, elbows and downpipes.
    for side, y in (("front", -3.69), ("rear", 3.69)):
        cylinder(f"KB_{side}_gutter", root, col, (0, y, 4.61), .085, 9.64,
                 MAT["metal"], "rain_gutter", 20, (0, math.pi / 2, 0), .006)
        for end, x in (("left", -4.82), ("right", 4.82)):
            disc(f"KB_{side}_gutter_cap_{end}", root, col, (x, y, 4.61), .09,
                 MAT["metal"], "gutter_end_cap", (0, math.pi / 2, 0), "micro")
    for corner, x, y in (("front_left", -4.76, -3.69), ("rear_right", 4.76, 3.69)):
        tube(f"KB_downpipe_{corner}", root, col,
             [(x, y, 4.61), (x, y, 4.25), (x, y + (.20 if y < 0 else -.20), 4.05),
              (x, y + (.20 if y < 0 else -.20), .44),
              (x + (.28 if x < 0 else -.28), y + (.20 if y < 0 else -.20), .18)], .055,
             MAT["metal"], "rain_downpipe", 1)
        for z in (1.20, 2.72):
            torus(f"KB_downpipe_collar_{corner}_{z:.2f}", root, col,
                  (x, y + (.20 if y < 0 else -.20), z), .065, .012,
                  MAT["brass"], "downpipe_collar", (math.pi / 2, 0, 0), 20, "micro")


def build_side_and_rear(root, col):
    framed_window(root, col, "KB_left_bake_window", (-4.685, -1.08, 2.24), (1.08, 1.72), "side", 1)
    framed_window(root, col, "KB_left_prep_window", (-4.685, 1.20, 2.30), (1.05, 1.62), "side", 1)
    box("KB_left_flower_sill", root, col, (-4.78, -1.08, 1.38), (.22, .68, .10),
        MAT["wood_dark"], "side_window_sill", .025)

    # Rear loading door has bump rail, canopy, hinges and route-worn threshold.
    box("KB_loading_door", root, col, (-2.78, 3.235, 1.69), (1.23, .08, 1.36),
        MAT["wood_dark"], "loading_door", .035)
    for index, x in enumerate((-3.64, -3.06, -2.48, -1.90)):
        box(f"KB_loading_door_board_{index:02}", root, col, (x, 3.33, 1.69), (.24, .025, 1.25),
            MAT["wood" if index % 2 else "wood_dark"], "loading_door_board", .018)
    for z in (.62, 1.69, 2.76):
        box(f"KB_loading_door_crossrail_{z:.2f}", root, col, (-2.78, 3.37, z), (1.12, .035, .075),
            MAT["metal"], "loading_door_reinforcement", .016)
    for index, z in enumerate((.76, 2.58)):
        box(f"KB_loading_door_hinge_{index:02}", root, col, (-3.88, 3.405, z), (.24, .035, .055),
            MAT["brass"], "loading_door_hinge", .01, tier="micro")
    cylinder("KB_loading_door_handle", root, col, (-1.76, 3.43, 1.70), .04, .29,
             MAT["brass"], "loading_door_handle", 18, (math.pi / 2, 0, 0), .006)
    box("KB_loading_threshold", root, col, (-2.78, 3.49, .35), (1.42, .40, .09),
        MAT["stucco_aged"], "loading_threshold", .028)
    box("KB_loading_bumper", root, col, (-2.78, 3.55, .58), (1.35, .08, .12),
        MAT["metal"], "loading_bumper", .025)
    box("KB_loading_canopy", root, col, (-2.78, 3.55, 3.36), (1.54, .62, .07),
        MAT["red"], "loading_canopy", .025, (-.22, 0, 0))
    for x in (-4.05, -1.51):
        tube(f"KB_loading_canopy_bracket_{x:+.2f}", root, col,
             [(x, 3.22, 3.37), (x, 3.77, 3.20), (x, 3.22, 2.94)], .026,
             MAT["metal"], "canopy_bracket", 1)

    framed_window(root, col, "KB_rear_work_window", (1.20, 3.245, 2.22), (3.72, 1.75), "front", 2)
    box("KB_rear_window_sill", root, col, (1.20, 3.33, 1.34), (1.97, .14, .11),
        MAT["wood_dark"], "rear_window_sill", .025)

    # Outdoor equipment makes the service side believable from a rear 3/4 view.
    box("KB_condenser_body", root, col, (4.90, 1.65, 1.02), (.47, .72, .66),
        MAT["sage"], "outdoor_condenser", .055)
    disc("KB_condenser_fan", root, col, (4.405, 1.65, 1.04), .36,
         MAT["metal"], "condenser_fan", (0, math.pi / 2, 0), "secondary")
    for index in range(8):
        angle = index * math.pi / 4
        box(f"KB_condenser_fan_blade_{index:02}", root, col,
            (4.37, 1.65 + math.cos(angle) * .16, 1.04 + math.sin(angle) * .16),
            (.018, .16, .025), MAT["metal"], "condenser_fan_blade", .006,
            (angle, 0, 0), "micro")
    for z in (.47, 1.57):
        box(f"KB_condenser_vent_{z:.2f}", root, col, (4.39, 1.65, z), (.02, .61, .018),
            MAT["metal"], "equipment_vent", .004, tier="micro")
    tube("KB_refrigerant_pipe", root, col,
         [(4.55, 2.18, 1.22), (4.55, 2.62, 1.22), (4.55, 2.62, 2.35)], .035,
         MAT["brass"], "service_pipe", 1)
    box("KB_electric_meter_box", root, col, (4.69, .05, 2.30), (.08, .33, .47),
        MAT["sage"], "electric_meter_box", .035)
    disc("KB_electric_meter_face", root, col, (4.595, .05, 2.46), .15,
         MAT["glass"], "electric_meter_glass", (0, math.pi / 2, 0), "secondary")
    tube("KB_meter_conduit", root, col, [(4.69, .05, 1.83), (4.69, .05, .39)], .026,
         MAT["metal"], "electrical_conduit", 1)

    # Flour sacks, hand truck and a return crate establish the rear work route.
    for index, (x, y, z, angle) in enumerate(((-.95, 3.75, .35, -.12), (-.40, 3.72, .34, .11))):
        sphere(f"KB_flour_sack_{index:02}", root, col, (x, y, z), (.25, .18, .34),
               MAT["flour"], "flour_sack", 18, 12, "secondary").rotation_euler.z = angle
        tube(f"KB_flour_sack_tie_{index:02}", root, col,
             [(x - .10, y, z + .30), (x, y, z + .37), (x + .10, y, z + .30)], .010,
             MAT["red"], "sack_tie", 1, "micro")
    box("KB_return_crate_base", root, col, (2.96, 3.72, .31), (.73, .48, .09),
        MAT["wood_dark"], "return_crate", .025)
    for index, z in enumerate((.48, .70, .92)):
        for side, y in (("front", 3.28), ("rear", 4.16)):
            box(f"KB_return_crate_{side}_slat_{index:02}", root, col, (2.96, y, z), (.70, .035, .065),
                MAT["wood"], "crate_slat", .016)
    for side, x in (("left", 2.31), ("right", 3.61)):
        for index, z in enumerate((.48, .70, .92)):
            box(f"KB_return_crate_{side}_slat_{index:02}", root, col, (x, 3.72, z), (.035, .45, .065),
                MAT["wood"], "crate_slat", .016)


def build_interior(root, col):
    # Interior wall lining stops daylight leaking while keeping openings genuine.
    box("KB_interior_rear_lining", root, col, (0, 2.83, 2.02), (4.18, .075, 1.56),
        MAT["stucco"], "interior_wall_lining", .018)
    box("KB_interior_right_lining", root, col, (4.22, 0, 2.02), (.075, 2.73, 1.56),
        MAT["stucco"], "interior_wall_lining", .018)

    # Front display counter: case, toe-kick, two glass layers, shelf and brass trim.
    box("KB_counter_carcass", root, col, (-1.26, -1.92, .78), (2.20, .48, .47),
        MAT["wood_dark"], "display_counter_carcass", .045)
    box("KB_counter_toe_kick", root, col, (-1.26, -2.16, .39), (2.08, .18, .11),
        MAT["metal"], "counter_toe_kick", .025)
    box("KB_counter_glass_front", root, col, (-1.26, -2.43, 1.30), (2.02, .025, .52),
        MAT["glass"], "display_case_glass", .012)
    box("KB_counter_glass_top", root, col, (-1.26, -1.98, 1.80), (2.02, .40, .025),
        MAT["glass"], "display_case_glass", .012)
    box("KB_counter_glass_back", root, col, (-1.26, -1.54, 1.30), (2.02, .025, .52),
        MAT["glass"], "display_case_glass", .012)
    box("KB_counter_display_shelf", root, col, (-1.26, -1.98, 1.17), (1.96, .36, .035),
        MAT["brass"], "display_shelf", .015)
    for side, x in (("left", -3.30), ("right", .78)):
        box(f"KB_counter_side_frame_{side}", root, col, (x, -1.98, 1.30), (.035, .45, .56),
            MAT["brass"], "display_case_frame", .014)

    loaf_positions = [(-2.75, -2.02, 1.38), (-2.15, -1.95, 1.35), (-1.52, -2.04, 1.36),
                      (-.88, -1.96, 1.35), (-.25, -2.04, 1.37), (.35, -1.95, 1.35)]
    for index, position in enumerate(loaf_positions):
        bread_loaf(f"KB_counter_loaf_{index:02}", root, col, position,
                   (.24, .15, .12), (0, 0, .08 * (-1) ** index))

    # Back-wall bread shelving: each upright, shelf and product is independently replaceable.
    for side, x in (("left", -3.46), ("right", 1.24)):
        box(f"KB_bread_shelf_upright_{side}", root, col, (x, 1.92, 1.87), (.07, .27, 1.36),
            MAT["wood_dark"], "bread_shelf_frame", .018)
    for level, z in enumerate((.64, 1.18, 1.72, 2.26, 2.80)):
        box(f"KB_bread_shelf_{level:02}", root, col, (-1.11, 1.92, z), (2.42, .35, .055),
            MAT["wood"], "bread_shelf", .022)
        for index, x in enumerate((-3.12, -2.46, -1.80, -1.14, -.48, .18, .84)):
            bread_loaf(f"KB_shelf_loaf_{level:02}_{index:02}", root, col,
                       (x, 1.68, z + .18), (.22, .14, .12), (0, 0, .05 * (-1) ** index))

    # Working counter, mixing bowl and proofing rack convey a functional bakery.
    box("KB_work_counter", root, col, (2.45, .58, .82), (1.22, .58, .10),
        MAT["wood"], "work_counter_top", .035)
    for side, x in (("left", 1.38), ("right", 3.52)):
        box(f"KB_work_counter_leg_{side}", root, col, (x, .58, .53), (.09, .48, .30),
            MAT["wood_dark"], "work_counter_leg", .022)
    sphere("KB_mixing_bowl", root, col, (2.65, .58, 1.02), (.38, .31, .18),
           MAT["flour"], "mixing_bowl", 24, 14, "secondary")
    torus("KB_mixing_bowl_rim", root, col, (2.65, .58, 1.16), .34, .025,
          MAT["brass"], "mixing_bowl_rim", segments=28, tier="micro")
    box("KB_proofing_rack_frame_left", root, col, (2.12, 2.15, 1.67), (.06, .34, 1.23),
        MAT["metal"], "proofing_rack_frame", .018)
    box("KB_proofing_rack_frame_right", root, col, (3.66, 2.15, 1.67), (.06, .34, 1.23),
        MAT["metal"], "proofing_rack_frame", .018)
    for level, z in enumerate((.58, .92, 1.26, 1.60, 1.94, 2.28, 2.62)):
        box(f"KB_proofing_tray_{level:02}", root, col, (2.89, 2.15, z), (.80, .35, .025),
            MAT["metal"], "proofing_tray", .01)
        for offset in (-.48, 0, .48):
            bread_loaf(f"KB_proofing_roll_{level:02}_{offset:+.2f}", root, col,
                       (2.89 + offset, 1.93, z + .10), (.16, .11, .075))
    for x in (2.12, 3.66):
        for y in (1.91, 2.39):
            cylinder(f"KB_rack_caster_{x:.2f}_{y:.2f}", root, col, (x, y, .32), .085, .045,
                     MAT["metal"], "rack_caster", 18, (math.pi / 2, 0, 0), .006, "micro")

    # Pendant lights are fixtures only; runtime can add real lights selectively.
    for index, x in enumerate((-2.2, .2, 2.6)):
        tube(f"KB_pendant_cable_{index:02}", root, col, [(x, -.55, 4.10), (x, -.55, 3.45)], .018,
             MAT["metal"], "pendant_cable", 1)
        cylinder(f"KB_pendant_shade_{index:02}", root, col, (x, -.55, 3.38), .28, .18,
                 MAT["red"], "pendant_shade", 24, bevel=.022)
        sphere(f"KB_pendant_bulb_{index:02}", root, col, (x, -.55, 3.22), (.10, .10, .13),
               MAT["flour"], "pendant_bulb", 18, 10, "secondary")


def build_weathering(root, col):
    # Wear follows water paths and human contact, rather than being random noise.
    patches = [
        ("front_left", (-3.90, -3.225, .60), (.25, .018, .17), .12),
        ("front_sill", (-1.70, -3.225, 1.08), (.52, .018, .07), -.03),
        ("left_ground", (-4.675, .20, .56), (.018, .45, .16), .04),
        ("rear_loading", (-1.36, 3.225, .75), (.22, .018, .20), -.11),
        ("right_pipe", (4.675, 2.96, .62), (.018, .19, .22), .05),
    ]
    for name, location, scale, angle in patches:
        box(f"KB_stucco_repair_{name}", root, col, location, scale,
            MAT["stucco_aged"], "stucco_repair_patch", .025, (0, 0, angle), "micro")
    for index, x in enumerate((-4.05, -3.92, 4.00)):
        y = -3.225 if index < 2 else 3.225
        box(f"KB_water_streak_{index:02}", root, col, (x, y, 1.70), (.035, .012, .53),
            MAT["stucco_aged"], "rain_water_streak", .014,
            (0, 0, .03 * (-1) ** index), "micro")
    # Door-handle polish, cart strikes, flour trail and crumbs are work-specific.
    box("KB_loading_cart_wear_left", root, col, (-3.83, 3.424, .82), (.07, .012, .18),
        MAT["stucco_aged"], "cart_impact_wear", .014, tier="micro")
    box("KB_loading_cart_wear_right", root, col, (-1.73, 3.424, .82), (.07, .012, .18),
        MAT["stucco_aged"], "cart_impact_wear", .014, tier="micro")
    for index, (x, y, sx, sy, rot) in enumerate(((-2.65, 2.10, .42, .24, .15), (-2.40, 1.38, .36, .18, -.2),
                                                 (-1.86, .95, .24, .15, .25))):
        box(f"KB_flour_floor_trace_{index:02}", root, col, (x, y, .405), (sx, sy, .008),
            MAT["flour"], "flour_work_trace", .018, (0, 0, rot), "micro")
    for index, (x, y) in enumerate(((-.55, -2.61), (-.30, -2.72), (.04, -2.58), (-1.96, -2.61))):
        sphere(f"KB_bread_crumb_{index:02}", root, col, (x, y, .425), (.028, .018, .012),
               MAT["bread"], "bread_crumb", 10, 6, "micro")
    # Sun-faded mend on the awning explains its maintained-but-lived-in condition.
    box("KB_awning_repair_patch", root, col, (.72, -3.668, 3.462), (.22, .19, .012),
        MAT["red"], "awning_repair_patch", .035, (.34, 0, .08), "micro")
    for index in range(4):
        cylinder(f"KB_awning_patch_stitch_{index:02}", root, col,
                 (.56 + index * .10, -3.83, 3.36 - index * .003), .008, .06,
                 MAT["flour"], "awning_repair_stitch", 10, (0, math.pi / 2, 0), .002, "micro")


def build_asset():
    root, collection = root_and_collection()
    build_shell(root, collection)
    build_facade(root, collection)
    build_roof_and_drainage(root, collection)
    build_side_and_rear(root, collection)
    build_interior(root, collection)
    build_weathering(root, collection)
    return root


def select_hierarchy(root):
    bpy.ops.object.select_all(action="DESELECT")
    root.select_set(True)
    for child in root.children_recursive:
        child.select_set(True)
    bpy.context.view_layer.objects.active = root


def export_asset(root):
    # Final exporter preflight.  The glTF add-on itself runs Mesh.validate and
    # warns on any correction; cleaning here keeps the delivery log pristine.
    for obj in root.children_recursive:
        if obj.type != "MESH":
            continue
        obj.data.update(calc_edges=True)
        for _ in range(4):
            if not obj.data.validate(verbose=False, clean_customdata=True):
                break
        obj.data.update(calc_edges=True)
    select_hierarchy(root)
    bpy.ops.export_scene.gltf(
        filepath=str(MODEL_PATH),
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_extras=True,
        export_materials="EXPORT",
        export_cameras=False,
        export_lights=False,
    )


def join_runtime_bucket(root, objects, tier, material_role):
    """Merge one semantic tier/material bucket for the web delivery GLB.

    The editable source has already been saved when this runs.  Therefore the
    join is a deliberately destructive delivery optimization, not a loss of
    the authored part hierarchy.
    """
    if not objects:
        return None
    # Build a fresh origin-space mesh instead of using bpy.ops.object.join().
    # The bucket contains rotated awning strips, bread scores and pipe curves;
    # an operator join can inherit an arbitrary active transform and shift a
    # merged island below ground.  Explicit world-space assembly is stable.
    combined = bmesh.new()
    for obj in objects:
        existing = set(combined.verts)
        combined.from_mesh(obj.data)
        new_vertices = [vertex for vertex in combined.verts if vertex not in existing]
        bmesh.ops.transform(combined, matrix=obj.matrix_world, verts=new_vertices)
    safe_material = "".join(character if character.isalnum() else "_" for character in material_role).strip("_")
    mesh = bpy.data.meshes.new(f"KB_RUNTIME_{tier}_{safe_material}_mesh")
    combined.to_mesh(mesh)
    combined.free()
    mesh.update()
    joined = bpy.data.objects.new(f"KB_RUNTIME_{tier}_{safe_material}", mesh)
    target_collection = objects[0].users_collection[0]
    target_collection.objects.link(joined)
    material = objects[0].active_material
    if material:
        joined.data.materials.append(material)
    joined["asset_id"] = "komugi_bakery"
    joined["part"] = f"runtime_merged_{tier}"
    joined["material_role"] = material_role
    joined["detail_tier"] = tier
    joined["source_parts_preserved_in"] = "blender/output/komugi_bakery.blend"
    joined.parent = root
    for obj in objects:
        bpy.data.objects.remove(obj, do_unlink=True)
    return joined


def apply_decimate(obj, ratio):
    if obj.type != "MESH" or ratio >= .995:
        return
    obj.data.calc_loop_triangles()
    if len(obj.data.loop_triangles) < 80:
        return
    modifier = obj.modifiers.new("Runtime triangle budget", "DECIMATE")
    modifier.decimate_type = "COLLAPSE"
    modifier.ratio = ratio
    modifier.use_collapse_triangulate = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.select_set(False)


def optimize_for_runtime(root):
    """Create a draw-call and triangle-budgeted delivery representation."""
    root["lod"] = "LOD0_gameplay"
    root["lod_triangle_gate"] = "70000"
    root["source_asset"] = "blender/output/komugi_bakery.blend"
    root["runtime_merge_policy"] = "secondary joined by material; micro retained in editable source"
    root["mobile_lod_policy"] = "delivery GLB omits micro; editable source retains every micro part"
    root["delivery_optimization"] = "primary silhouette preserved; repeat goods decimated; micro omitted"
    root["omitted_delivery_tier"] = "micro"

    buckets = {}
    for obj in list(root.children_recursive):
        if obj.type != "MESH" or obj.get("detail_tier") == "primary":
            continue
        tier = obj.get("detail_tier", "secondary")
        role = obj.get("material_role", obj.active_material.name if obj.active_material else "unassigned")
        buckets.setdefault((tier, role), []).append(obj)

    merged = []
    for (tier, role), objects in sorted(buckets.items()):
        if tier == "micro":
            for obj in objects:
                bpy.data.objects.remove(obj, do_unlink=True)
            continue
        joined = join_runtime_bucket(root, objects, tier, role)
        if joined:
            merged.append(joined)
    for obj in merged:
        apply_decimate(obj, .36)

    runtime_meshes = [obj for obj in root.children_recursive if obj.type == "MESH"]
    current_triangles = triangle_count(runtime_meshes)
    # A corrective pass makes the 70k game gate deterministic even if future
    # artists add product variants to the source asset.
    if current_triangles > 68000:
        correction = max(.30, min(.92, 64000 / current_triangles))
        for obj in runtime_meshes:
            ratio = correction if obj.get("detail_tier") != "primary" else max(.72, correction)
            apply_decimate(obj, ratio)
    root["runtime_mesh_count"] = len([obj for obj in root.children_recursive if obj.type == "MESH"])
    root["runtime_triangle_count"] = triangle_count(
        [obj for obj in root.children_recursive if obj.type == "MESH"]
    )


def look_at(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def setup_preview():
    ground = pbr("KB Preview Stone", "#9d9386", .94, grain=True)
    bpy.ops.mesh.primitive_plane_add(size=36, location=(0, 0, -.01))
    plane = bpy.context.object
    plane.name = "PREVIEW_Ground_NotExported"
    plane.data.materials.append(ground)
    # Courtyard slabs provide scale and keep contact shadows readable.
    seam = pbr("KB Preview Stone Joint", "#514e49", .98)
    for x in range(-9, 10):
        tube(f"PREVIEW_StoneJointX_{x:+03}", None, bpy.context.scene.collection,
             [(x, -7, .002), (x, 7, .002)], .012, seam, "preview", 1)
    for y in range(-7, 8):
        tube(f"PREVIEW_StoneJointY_{y:+03}", None, bpy.context.scene.collection,
             [(-9, y, .002), (9, y, .002)], .012, seam, "preview", 1)
    bpy.ops.object.camera_add(location=(12.5, -15.5, 9.2))
    camera = bpy.context.object
    camera.name = "PREVIEW_Camera"
    camera.data.lens = 51
    look_at(camera, (0, 0, 2.55))
    bpy.context.scene.camera = camera
    for name, location, energy, size, color in (
        ("PREVIEW_Key", (-7.0, -9.0, 13.0), 1500, 6.0, (1.0, .78, .58)),
        ("PREVIEW_Fill", (11.0, -2.0, 8.0), 950, 7.0, (.60, .76, 1.0)),
        ("PREVIEW_Rim", (-4.0, 9.0, 11.0), 1250, 5.0, (1.0, .60, .38)),
    ):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = name
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.data.color = color
        look_at(light, (0, 0, 2.4))
    # A warm practical used only for art review exposes the bread counter and
    # shelf depth through the wavy storefront glass; runtime remains free to
    # choose its own light budget.
    bpy.ops.object.light_add(type="POINT", location=(-1.20, -1.20, 2.75))
    interior = bpy.context.object
    interior.name = "PREVIEW_InteriorPractical"
    interior.data.energy = 330
    interior.data.color = (1.0, .53, .24)
    interior.data.shadow_soft_size = 1.5
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = 1600
    scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(PREVIEW_PATH)
    scene.world.color = (.045, .062, .070)
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.render.image_settings.color_mode = "RGBA"
    scene.camera.data.dof.use_dof = True
    scene.camera.data.dof.focus_object = bpy.data.objects.get("KB_customer_door")
    scene.camera.data.dof.aperture_fstop = 10.0


def triangle_count(objects):
    total = 0
    for obj in objects:
        if obj.type != "MESH":
            continue
        obj.data.calc_loop_triangles()
        total += len(obj.data.loop_triangles)
    return total


def reimport_validate():
    reset_scene()
    bpy.ops.import_scene.gltf(filepath=str(MODEL_PATH))
    objects = list(bpy.context.scene.objects)
    roots = [obj for obj in objects if obj.get("asset_id") == "komugi_bakery" and obj.get("building") == "hero"]
    if len(roots) != 1:
        raise RuntimeError(f"Expected one semantic root after GLB reimport, found {len(roots)}")
    meshes = [obj for obj in objects if obj.type == "MESH"]
    untagged = [obj.name for obj in meshes if not obj.get("part") or not obj.get("material_role") or not obj.get("detail_tier")]
    if untagged:
        raise RuntimeError(f"Reimported meshes missing semantic extras: {untagged[:8]}")
    world_corners = []
    for obj in meshes:
        world_corners.extend(obj.matrix_world @ Vector(corner) for corner in obj.bound_box)
    minimum = [min(point[i] for point in world_corners) for i in range(3)]
    maximum = [max(point[i] for point in world_corners) for i in range(3)]
    triangles = triangle_count(meshes)
    materials = len({slot.material.name for obj in meshes for slot in obj.material_slots if slot.material})
    report = {
        "asset_id": roots[0].get("asset_id"),
        "building": roots[0].get("building"),
        "units": roots[0].get("units"),
        "objects": len(objects),
        "meshes": len(meshes),
        "vertices": sum(len(obj.data.vertices) for obj in meshes),
        "triangles": triangles,
        "materials": materials,
        "bounds_min": [round(value, 4) for value in minimum],
        "bounds_max": [round(value, 4) for value in maximum],
        "glb_bytes": MODEL_PATH.stat().st_size,
        "semantic_meshes": len(meshes) - len(untagged),
        "triangle_gate": 70000,
        "material_gate": "8-12",
        "status": "PASS" if triangles <= 70000 and 8 <= materials <= 12 else "FAIL",
    }
    if minimum[2] < -.002:
        raise RuntimeError(f"Asset penetrates ground: min Z {minimum[2]:.4f}")
    if report["status"] != "PASS":
        raise RuntimeError(
            f"Runtime art gate failed: {triangles} triangles / {materials} materials"
        )
    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main():
    reset_scene()
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0
    bpy.context.scene.unit_settings.length_unit = "METERS"
    make_materials()
    root = build_asset()
    bpy.context.preferences.filepaths.save_version = 0
    select_hierarchy(root)
    bpy.ops.wm.save_as_mainfile(filepath=str(BLEND_PATH))
    setup_preview()
    bpy.ops.render.render(write_still=True)
    # Reopen the high-detail authoring source after previewing, then derive a
    # delivery-only mesh layout.  The .blend continues to expose all fine parts.
    bpy.ops.wm.open_mainfile(filepath=str(BLEND_PATH))
    root = bpy.data.objects["komugi_bakery"]
    optimize_for_runtime(root)
    export_asset(root)
    report = reimport_validate()
    print("KOMUGI_BAKERY_REPORT=" + json.dumps(report, ensure_ascii=False))
    print(f"GLB: {MODEL_PATH}")
    print(f"Editable source: {BLEND_PATH}")
    print(f"Preview: {PREVIEW_PATH}")


if __name__ == "__main__":
    main()
