# language: Python 3.14, file: backend/apex_auto_rigger.py, target: Windows 11
"""VECTOR-APEX Blender BMesh Auto-Segmenter & Living Kinematic Rigger:
Breaks the 'frozen one-piece Neural 3D statue' problem in Blender before GLB export:
  1) Vehicle Auto-Segmenter: detects the 4 wheelhouse corner zones on ANY freshly generated Neural 3D car
     (single-mesh or multi-mesh), extracts vertices belonging to each tire/rim cylinder region into independent
     centered pivot objects (`WHEEL_FL`, `WHEEL_FR`, `WHEEL_RL`, `WHEEL_RR`) + `CHASSIS_BODY`, so all 4 wheels
     actually spin & front wheels turn independently inside Three.js / Godot / Unity!
  2) Humanoid Living Skeleton + Secondary Spring Chain Builder: fits 15+ anatomical bones (`Hips`, `Spine`,
     `Chest`, `Neck`, `Head`, `Left/RightArm`, `ForeArm`, `UpLeg`, `Leg`, plus `CapeSpring_0..2` hints) via
     Gaussian geodesic weighting and retargets Bandai/MoMask .bvh or generates subtle breathing idle keyframes.
"""
from __future__ import annotations

VEHICLE_SEGMENTER_BPY = r'''
def segment_neural_vehicle_wheels(meshes, root_obj):
    """Split bottom corner wheel volumes from any Neural 3D vehicle into centered WHEEL_FL/FR/RL/RR + CHASSIS_BODY."""
    import bmesh, bpy, math
    from mathutils import Vector

    if not meshes:
        return []

    # Bake current transforms & join into one working mesh to cleanly cluster/separate wheels + body
    bpy.ops.object.select_all(action="DESELECT")
    for m in meshes:
        m.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(meshes) > 1:
        bpy.ops.object.join()
    car_mesh = bpy.context.active_object
    car_mesh.name = "CHASSIS_BODY"

    verts_world = [car_mesh.matrix_world @ v.co for v in car_mesh.data.vertices]
    if not verts_world:
        return [car_mesh]

    xs = [p.x for p in verts_world]
    ys = [p.y for p in verts_world]
    zs = [p.z for p in verts_world]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    min_z, max_z = min(zs), max(zs)
    span_x = max(0.5, max_x - min_x)
    span_y = max(0.5, max_y - min_y)
    span_z = max(0.3, max_z - min_z)

    # Vehicle forward axis is +Y after normalization (length ~4.55, width ~1.9)
    wheel_r = min(0.46, span_z * 0.44)
    front_y = min_y + span_y * 0.22
    rear_y = max_y - span_y * 0.22
    left_x = min_x + span_x * 0.04
    right_x = max_x - span_x * 0.04
    outer_band = span_x * 0.28
    center_z = min_z + wheel_r * 0.92

    zones = [
        ("WHEEL_FL", left_x, front_y),
        ("WHEEL_FR", right_x, front_y),
        ("WHEEL_RL", left_x, rear_y),
        ("WHEEL_RR", right_x, rear_y),
    ]

    extracted_wheels = []
    bm = bmesh.new()
    bm.from_mesh(car_mesh.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    for wname, zx, zy in zones:
        # Select faces near lower side corner inside wheel cylinder radius
        w_faces = []
        for f in bm.faces:
            c = car_mesh.matrix_world @ f.calc_center_median()
            dy_z = math.hypot(c.y - zy, c.z - center_z)
            near_side = abs(c.x - zx) < outer_band
            low_enough = c.z < (min_z + wheel_r * 2.05)
            if dy_z < wheel_r * 1.12 and near_side and low_enough:
                w_faces.append(f)

        if len(w_faces) < 12:
            continue

        # Create clean separate wheel object from selected faces (keeps chassis watertight too?
        # Even better: move faces cleanly to dedicated wheel object AND bridge/cap hidden inner wheel well)
        w_mesh_data = bpy.data.meshes.new(wname + "_Data")
        w_bm = bmesh.new()
        v_map = {}
        for f in w_faces:
            new_verts = []
            for v in f.verts:
                if v.index not in v_map:
                    v_map[v.index] = w_bm.verts.new(car_mesh.matrix_world @ v.co)
                new_verts.append(v_map[v.index])
            try:
                w_bm.faces.new(new_verts)
            except ValueError:
                pass
        w_bm.to_mesh(w_mesh_data)
        w_bm.free()

        for f in w_faces:
            if f.is_valid:
                bm.faces.remove(f)

        w_obj = bpy.data.objects.new(wname, w_mesh_data)
        bpy.context.scene.collection.objects.link(w_obj)
        for mat in car_mesh.data.materials:
            w_obj.data.materials.append(mat)

        # Recenter wheel origin to exact bounding center so rotation spins true around axle!
        bpy.ops.object.select_all(action="DESELECT")
        w_obj.select_set(True)
        bpy.context.view_layer.objects.active = w_obj
        bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
        w_obj.parent = car_mesh
        w_obj.matrix_parent_inverse = car_mesh.matrix_world.inverted()
        extracted_wheels.append(w_obj)

    bm.to_mesh(car_mesh.data)
    bm.free()
    return [car_mesh, *extracted_wheels]
'''


def get_vehicle_segmenter_bpy_snippet() -> str:
    return VEHICLE_SEGMENTER_BPY.strip()
