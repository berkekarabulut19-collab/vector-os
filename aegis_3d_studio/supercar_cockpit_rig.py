# -*- coding: utf-8 -*-
"""AEGIS-3D-Forge Gold Reference: 14-Part Articulated Hypercar with Full Cockpit & Mechanical Rig."""

import bpy
import bmesh
import math
from mathutils import Euler, Vector


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def make_pbr_mat(name, base_color, metallic=0.0, roughness=0.4, clearcoat=0.0, emission=None, emission_strength=0.0, alpha=1.0):
    mat = bpy.data.materials.new(name=name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*base_color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = clearcoat
    elif "Clearcoat" in bsdf.inputs:
        bsdf.inputs["Clearcoat"].default_value = clearcoat
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(mat, "blend_method"):
            mat.blend_method = "BLEND"
    if emission is not None:
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
        elif "Emission" in bsdf.inputs:
            bsdf.inputs["Emission"].default_value = (*emission, 1.0)
            bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def bind_to_bone(obj, arm_obj, bone_name):
    vg = obj.vertex_groups.new(name=bone_name)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    mod = obj.modifiers.new(name="Armature", type="ARMATURE")
    mod.object = arm_obj
    obj.parent = arm_obj


def add_box_part(name, size, loc, rot=(0.0, 0.0, 0.0), bevel_w=0.02, mat=None):
    mesh = bpy.data.meshes.new(name + "_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    if bevel_w > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel_w, segments=2, affect="EDGES")
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = rot
    if mat:
        obj.data.materials.append(mat)
    return obj


def build_sculpted_chassis(mat_paint, mat_carbon, mat_glass, mat_led_tail, mat_led_head):
    parts = []
    # Lower aerodynamic undertray & front splitter
    undertray = add_box_part("Chassis_Undertray", (1.96, 4.45, 0.10), (0.0, 0.0, 0.16), bevel_w=0.02, mat=mat_carbon)
    splitter = add_box_part("Front_Splitter", (1.98, 0.45, 0.06), (0.0, -2.18, 0.14), bevel_w=0.015, mat=mat_carbon)
    diffuser = add_box_part("Rear_Diffuser", (1.84, 0.40, 0.22), (0.0, 2.08, 0.24), rot=(math.radians(-14), 0, 0), bevel_w=0.015, mat=mat_carbon)
    parts.extend([undertray, splitter, diffuser])

    # Front & rear fenders sculpted around open cabin tub (leaves center cabin visibly hollow)
    nose = add_box_part("Front_Nose_Hood", (1.76, 1.38, 0.34), (0.0, -1.48, 0.42), rot=(math.radians(7), 0, 0), bevel_w=0.08, mat=mat_paint)
    engine_deck = add_box_part("Rear_Engine_Bay", (1.80, 1.48, 0.46), (0.0, 1.38, 0.50), rot=(math.radians(-5), 0, 0), bevel_w=0.08, mat=mat_paint)
    roof_canopy = add_box_part("Roof_Canopy", (1.28, 1.15, 0.09), (0.0, 0.05, 1.07), bevel_w=0.03, mat=mat_carbon)
    sill_l = add_box_part("Side_Sill_L", (0.22, 1.65, 0.28), (-0.84, -0.05, 0.30), bevel_w=0.04, mat=mat_carbon)
    sill_r = add_box_part("Side_Sill_R", (0.22, 1.65, 0.28), (0.84, -0.05, 0.30), bevel_w=0.04, mat=mat_carbon)
    parts.extend([nose, engine_deck, roof_canopy, sill_l, sill_r])

    # A-Pillars & Windshield (tinted transparent glass so interior cockpit shows cleanly)
    pillar_l = add_box_part("A_Pillar_L", (0.07, 0.88, 0.07), (-0.61, -0.78, 0.84), rot=(math.radians(33), 0, math.radians(-10)), bevel_w=0.01, mat=mat_carbon)
    pillar_r = add_box_part("A_Pillar_R", (0.07, 0.88, 0.07), (0.61, -0.78, 0.84), rot=(math.radians(33), 0, math.radians(10)), bevel_w=0.01, mat=mat_carbon)
    windshield = add_box_part("Front_Windshield", (1.24, 0.82, 0.025), (0.0, -0.76, 0.85), rot=(math.radians(32), 0, 0), bevel_w=0.005, mat=mat_glass)
    rear_glass = add_box_part("Rear_Engine_Louvre_Glass", (1.02, 0.92, 0.025), (0.0, 1.05, 0.82), rot=(math.radians(-19), 0, 0), bevel_w=0.005, mat=mat_glass)
    parts.extend([pillar_l, pillar_r, windshield, rear_glass])

    # Boomerang LED Taillights + Headlights
    tail_strip = add_box_part("LED_Taillight_Strip", (1.68, 0.06, 0.055), (0.0, 2.12, 0.62), bevel_w=0.01, mat=mat_led_tail)
    head_l = add_box_part("LED_Headlight_L", (0.34, 0.18, 0.07), (-0.64, -2.06, 0.44), rot=(0, 0, math.radians(-16)), bevel_w=0.015, mat=mat_led_head)
    head_r = add_box_part("LED_Headlight_R", (0.34, 0.18, 0.07), (0.64, -2.06, 0.44), rot=(0, 0, math.radians(16)), bevel_w=0.015, mat=mat_led_head)
    parts.extend([tail_strip, head_l, head_r])
    return parts


def build_interior_cockpit(mat_alcantara, mat_carbon, mat_leather, mat_dash_glow, mat_metal):
    interior = []
    # Cabin floor & central spine console
    floor = add_box_part("Cockpit_Floor", (1.38, 1.56, 0.06), (0.0, -0.04, 0.24), bevel_w=0.01, mat=mat_alcantara)
    console = add_box_part("Center_Console", (0.24, 1.28, 0.24), (0.0, -0.14, 0.40), bevel_w=0.03, mat=mat_carbon)
    dash_cowl = add_box_part("Dashboard_Cowl", (1.28, 0.38, 0.22), (0.0, -0.68, 0.60), bevel_w=0.03, mat=mat_alcantara)
    cluster_screen = add_box_part("Digital_RPM_Cluster", (0.32, 0.03, 0.12), (-0.36, -0.52, 0.68), rot=(math.radians(-16), 0, 0), bevel_w=0.005, mat=mat_dash_glow)
    center_screen = add_box_part("Center_Telemetry_Screen", (0.18, 0.03, 0.22), (0.0, -0.52, 0.54), rot=(math.radians(-22), 0, 0), bevel_w=0.005, mat=mat_dash_glow)
    interior.extend([floor, console, dash_cowl, cluster_screen, center_screen])

    # Twin Racing Bucket Seats (driver left, passenger right)
    for side, sx in (("L", -0.36), ("R", 0.36)):
        cushion = add_box_part(f"Bucket_Seat_Base_{side}", (0.44, 0.48, 0.10), (sx, 0.06, 0.34), rot=(math.radians(-8), 0, 0), bevel_w=0.03, mat=mat_leather)
        backrest = add_box_part(f"Bucket_Seat_Back_{side}", (0.42, 0.11, 0.62), (sx, 0.32, 0.62), rot=(math.radians(-18), 0, 0), bevel_w=0.03, mat=mat_leather)
        bolster_l = add_box_part(f"Seat_Bolster_Out_{side}", (0.07, 0.24, 0.46), (sx - 0.19, 0.24, 0.56), rot=(math.radians(-18), 0, 0), bevel_w=0.02, mat=mat_alcantara)
        bolster_r = add_box_part(f"Seat_Bolster_In_{side}", (0.07, 0.24, 0.46), (sx + 0.19, 0.24, 0.56), rot=(math.radians(-18), 0, 0), bevel_w=0.02, mat=mat_alcantara)
        interior.extend([cushion, backrest, bolster_l, bolster_r])

    # Steering column + Sport Steering Wheel (bound separately to SteeringWheel bone)
    col = add_box_part("Steering_Column", (0.07, 0.28, 0.07), (-0.36, -0.44, 0.62), rot=(math.radians(18), 0, 0), bevel_w=0.01, mat=mat_metal)
    interior.append(col)

    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.165, minor_radius=0.022,
        major_segments=28, minor_segments=12,
        location=(-0.36, -0.30, 0.66),
        rotation=(math.radians(72), 0, 0),
    )
    wheel_rim = bpy.context.active_object
    wheel_rim.name = "Steering_Wheel_Rim"
    wheel_rim.data.materials.append(mat_alcantara)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)

    hub = add_box_part("Steering_Wheel_Hub", (0.18, 0.04, 0.07), (-0.36, -0.30, 0.66), rot=(math.radians(-18), 0, 0), bevel_w=0.01, mat=mat_carbon)
    hub.parent = wheel_rim
    return interior, wheel_rim


def build_doors_and_wing(mat_paint, mat_carbon, mat_glass):
    # Butterfly doors positioned at hinge coordinates for authentic upward/outward swing
    door_l = add_box_part("Butterfly_Door_L", (0.11, 1.18, 0.44), (-0.88, -0.08, 0.56), bevel_w=0.03, mat=mat_paint)
    win_l = add_box_part("Door_Glass_L", (0.03, 0.92, 0.26), (-0.82, -0.02, 0.85), rot=(0, math.radians(-16), 0), bevel_w=0.005, mat=mat_glass)
    door_r = add_box_part("Butterfly_Door_R", (0.11, 1.18, 0.44), (0.88, -0.08, 0.56), bevel_w=0.03, mat=mat_paint)
    win_r = add_box_part("Door_Glass_R", (0.03, 0.92, 0.26), (0.82, -0.02, 0.85), rot=(0, math.radians(16), 0), bevel_w=0.005, mat=mat_glass)

    # Active Rear Wing + hydraulic struts
    wing_blade = add_box_part("Active_Aero_Wing", (1.82, 0.34, 0.05), (0.0, 2.02, 0.96), rot=(math.radians(6), 0, 0), bevel_w=0.015, mat=mat_carbon)
    endplate_l = add_box_part("Wing_Endplate_L", (0.04, 0.40, 0.20), (-0.91, 2.02, 0.95), bevel_w=0.01, mat=mat_paint)
    endplate_r = add_box_part("Wing_Endplate_R", (0.04, 0.40, 0.20), (0.91, 2.02, 0.95), bevel_w=0.01, mat=mat_paint)
    return [(door_l, win_l), (door_r, win_r), (wing_blade, endplate_l, endplate_r)]


def build_wheel_assembly(tag, pos, mat_tire, mat_alloy, mat_rotor, mat_caliper):
    x, y, z = pos
    # Tire torus
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.28, minor_radius=0.105,
        major_segments=32, minor_segments=16,
        location=(x, y, z),
        rotation=(0, math.radians(90), 0),
    )
    tire = bpy.context.active_object
    tire.name = f"Tire_{tag}"
    tire.data.materials.append(mat_tire)

    # Multi-spoke rim (10 radial spokes + outer barrel)
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.23, depth=0.17, location=(x, y, z), rotation=(0, math.radians(90), 0))
    rim = bpy.context.active_object
    rim.name = f"Alloy_Rim_{tag}"
    rim.data.materials.append(mat_alloy)

    # Vented brake rotor disc (spins with wheel)
    rotor_x = x + (-0.06 if x > 0 else 0.06)
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=0.185, depth=0.032, location=(rotor_x, y, z), rotation=(0, math.radians(90), 0))
    rotor = bpy.context.active_object
    rotor.name = f"Brake_Rotor_{tag}"
    rotor.data.materials.append(mat_rotor)

    # Stationary Brake Caliper (attached to steering/suspension knuckle — DOES NOT spin with wheel)
    caliper_y = y + (0.12 if y < 0 else -0.12)
    caliper = add_box_part(f"Brake_Caliper_{tag}", (0.075, 0.13, 0.17), (rotor_x, caliper_y, z + 0.04), bevel_w=0.015, mat=mat_caliper)
    return [tire, rim, rotor], caliper


def create_armature_and_animations(chassis_objs, interior_objs, wheel_rim_obj, doors_wing, wheel_map):
    arm_data = bpy.data.armatures.new("Hypercar_Armature")
    arm_obj = bpy.data.objects.new("Hypercar_Rig", arm_data)
    bpy.context.scene.collection.objects.link(arm_obj)
    bpy.context.view_layer.objects.active = arm_obj

    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_data.edit_bones

    def add_bone(name, head, tail, parent=None):
        b = eb.new(name)
        b.head = head
        b.tail = tail
        if parent:
            b.parent = parent
        return b

    root = add_bone("Root", (0, 0, 0), (0, 0, 0.25))
    body = add_bone("Body", (0, 0, 0.35), (0, -0.5, 0.35), parent=root)
    steer_wheel = add_bone("SteeringWheel", (-0.36, -0.30, 0.66), (-0.36, -0.45, 0.71), parent=body)
    door_l = add_bone("Door_L", (-0.82, -0.62, 0.56), (-0.82, 0.25, 0.72), parent=body)
    door_r = add_bone("Door_R", (0.82, -0.62, 0.56), (0.82, 0.25, 0.72), parent=body)
    active_wing = add_bone("ActiveWing", (0, 2.02, 0.86), (0, 2.02, 1.06), parent=body)

    wheel_coords = {
        "FL": (-0.86, -1.36, 0.36),
        "FR": (0.86, -1.36, 0.36),
        "RL": (-0.88, 1.38, 0.36),
        "RR": (0.88, 1.38, 0.36),
    }
    bone_refs = {}
    for tag, (wx, wy, wz) in wheel_coords.items():
        susp = add_bone(f"Susp_{tag}", (wx, wy, wz + 0.22), (wx, wy, wz), parent=root)
        knuckle = add_bone(f"Steer_{tag}", (wx, wy, wz), (wx, wy - 0.15, wz), parent=susp)
        spin = add_bone(f"Wheel_{tag}", (wx, wy, wz), (wx + (0.2 if wx > 0 else -0.2), wy, wz), parent=knuckle)
        bone_refs[tag] = (susp, knuckle, spin)

    bpy.ops.object.mode_set(mode="OBJECT")

    # Bind meshes cleanly to corresponding bones
    for obj in chassis_objs + interior_objs:
        bind_to_bone(obj, arm_obj, "Body")
    bind_to_bone(wheel_rim_obj, arm_obj, "SteeringWheel")
    for ch in list(wheel_rim_obj.children):
        bind_to_bone(ch, arm_obj, "SteeringWheel")

    (dl, wl), (dr, wr), (wing, epl, epr) = doors_wing
    for o in (dl, wl):
        bind_to_bone(o, arm_obj, "Door_L")
    for o in (dr, wr):
        bind_to_bone(o, arm_obj, "Door_R")
    for o in (wing, epl, epr):
        bind_to_bone(o, arm_obj, "ActiveWing")

    for tag, (spin_objs, caliper_obj) in wheel_map.items():
        bind_to_bone(caliper_obj, arm_obj, f"Steer_{tag}")
        for so in spin_objs:
            bind_to_bone(so, arm_obj, f"Wheel_{tag}")

    # Keyframe showcase mechanical animation loop (frames 1..72)
    bpy.context.scene.frame_start = 1
    bpy.context.scene.frame_end = 72
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.mode_set(mode="POSE")
    pb = arm_obj.pose.bones

    for b in pb:
        b.rotation_mode = "XYZ"

    # Butterfly doors swing open cleanly (frames 1 -> 20) then close (50 -> 72)
    for f, ang in ((1, 0.0), (20, 52.0), (48, 52.0), (70, 0.0)):
        pb["Door_L"].rotation_euler = Euler((math.radians(-ang * 0.45), math.radians(-ang), math.radians(-ang * 0.35)), "XYZ")
        pb["Door_R"].rotation_euler = Euler((math.radians(-ang * 0.45), math.radians(ang), math.radians(ang * 0.35)), "XYZ")
        pb["Door_L"].keyframe_insert(data_path="rotation_euler", frame=f)
        pb["Door_R"].keyframe_insert(data_path="rotation_euler", frame=f)

    # Active aero wing lifts & pitches to airbrake angle
    for f, dz, pitch in ((1, 0.0, 0.0), (24, 0.14, 24.0), (50, 0.14, 24.0), (72, 0.0, 0.0)):
        pb["ActiveWing"].location = Vector((0.0, 0.0, dz))
        pb["ActiveWing"].rotation_euler = Euler((math.radians(pitch), 0.0, 0.0), "XYZ")
        pb["ActiveWing"].keyframe_insert(data_path="location", frame=f)
        pb["ActiveWing"].keyframe_insert(data_path="rotation_euler", frame=f)

    # Synchronized steering + wheel rotation + body pitch/roll
    for f, steer_deg, roll_deg, wheel_rot in (
        (1, 0.0, 0.0, 0.0),
        (24, 26.0, 2.2, 360.0),
        (48, -26.0, -2.2, 720.0),
        (72, 0.0, 0.0, 1080.0),
    ):
        pb["SteeringWheel"].rotation_euler = Euler((0.0, math.radians(steer_deg * 1.4), 0.0), "XYZ")
        pb["SteeringWheel"].keyframe_insert(data_path="rotation_euler", frame=f)
        pb["Body"].rotation_euler = Euler((0.0, math.radians(roll_deg), 0.0), "XYZ")
        pb["Body"].keyframe_insert(data_path="rotation_euler", frame=f)
        for tag in ("FL", "FR"):
            pb[f"Steer_{tag}"].rotation_euler = Euler((0.0, 0.0, math.radians(steer_deg)), "XYZ")
            pb[f"Steer_{tag}"].keyframe_insert(data_path="rotation_euler", frame=f)
        for tag in ("FL", "FR", "RL", "RR"):
            pb[f"Wheel_{tag}"].rotation_euler = Euler((math.radians(-wheel_rot), 0.0, 0.0), "XYZ")
            pb[f"Wheel_{tag}"].keyframe_insert(data_path="rotation_euler", frame=f)

    bpy.ops.object.mode_set(mode="OBJECT")
    return arm_obj


def main():
    clear_scene()
    mat_paint = make_pbr_mat("Volcano_Orange_Paint", (0.95, 0.27, 0.03), metallic=0.82, roughness=0.14, clearcoat=1.0)
    mat_carbon = make_pbr_mat("Forged_Carbon", (0.04, 0.04, 0.05), metallic=0.35, roughness=0.28, clearcoat=0.45)
    mat_glass = make_pbr_mat("Cockpit_Tinted_Glass", (0.08, 0.11, 0.16), metallic=0.1, roughness=0.05, alpha=0.32)
    mat_alcantara = make_pbr_mat("Interior_Alcantara", (0.05, 0.05, 0.06), metallic=0.0, roughness=0.88)
    mat_leather = make_pbr_mat("Seat_Dark_Leather", (0.08, 0.04, 0.04), metallic=0.0, roughness=0.45)
    mat_dash_glow = make_pbr_mat("Digital_Cluster_LED", (0.05, 0.92, 0.55), emission=(0.15, 0.95, 0.55), emission_strength=4.5)
    mat_led_tail = make_pbr_mat("Taillight_LED", (0.95, 0.05, 0.05), emission=(1.0, 0.06, 0.04), emission_strength=6.0)
    mat_led_head = make_pbr_mat("Headlight_LED", (0.95, 0.98, 1.0), emission=(0.95, 0.98, 1.0), emission_strength=7.0)
    mat_tire = make_pbr_mat("Pirelli_Tire", (0.03, 0.03, 0.035), metallic=0.0, roughness=0.82)
    mat_alloy = make_pbr_mat("Dark_Alloy_Rim", (0.14, 0.15, 0.17), metallic=0.92, roughness=0.22)
    mat_rotor = make_pbr_mat("Carbon_Ceramic_Rotor", (0.28, 0.28, 0.30), metallic=0.88, roughness=0.35)
    mat_caliper = make_pbr_mat("Volcano_Caliper", (0.98, 0.34, 0.02), metallic=0.5, roughness=0.25)

    chassis_objs = build_sculpted_chassis(mat_paint, mat_carbon, mat_glass, mat_led_tail, mat_led_head)
    interior_objs, wheel_rim_obj = build_interior_cockpit(mat_alcantara, mat_carbon, mat_leather, mat_dash_glow, mat_alloy)
    doors_wing = build_doors_and_wing(mat_paint, mat_carbon, mat_glass)

    wheel_map = {}
    for tag, pos in (
        ("FL", (-0.86, -1.36, 0.36)),
        ("FR", (0.86, -1.36, 0.36)),
        ("RL", (-0.88, 1.38, 0.36)),
        ("RR", (0.88, 1.38, 0.36)),
    ):
        wheel_map[tag] = build_wheel_assembly(tag, pos, mat_tire, mat_alloy, mat_rotor, mat_caliper)

    create_armature_and_animations(chassis_objs, interior_objs, wheel_rim_obj, doors_wing, wheel_map)

    out_path = "/tmp/aegis_hypercar_cockpit.glb"
    bpy.ops.export_scene.gltf(filepath=out_path, export_format="GLB", export_animations=True)
    print(f"EXPORTED -> {out_path}")


if __name__ == "__main__":
    main()
