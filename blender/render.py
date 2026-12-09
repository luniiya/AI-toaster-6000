"""
TOASTER-400 procedural scene + renders.

Builds the whole kit from primitives (windowed pop-up toaster, base plate,
AMOLED-faced front visor with camera, rear camera, electronics pod, smart plug),
then renders:
  hero, side  photoreal views, quartz elements glowing, eyes on
  exploded    exploded view + label anchors (JSON for the Typst overlay)
  step1..6    clay-style assembly steps, the new part highlighted
  electronics close-up of the Pi 5 + MAX31855 wiring
  h100        the "inference toasting" gag

Run:  python3 blender/render.py --out report/renders [--preview] [--only hero,step1]
Needs the `bpy` wheel (pip install bpy), CPU Cycles + OpenImageDenoise.
Units are metres. Toaster long axis = X, its windows face -Y (user) and +Y (wall).\nRun analysis/face_sheet.py first: it writes the eye textures.
"""
import argparse
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
MATS = {}
GROUPS = {}          # name -> list of objects (for clay highlighting / exploding)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    MATS.clear()
    GROUPS.clear()


def tag(obj, *groups):
    for g in groups:
        GROUPS.setdefault(g, []).append(obj)
    return obj


def mat(name, color=(0.8, 0.8, 0.8), metallic=0.0, rough=0.5, transmission=0.0,
        ior=1.45, emission=None, strength=0.0, alpha=1.0, coat=0.0, noise_bump=0.0,
        noise_scale=200.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["IOR"].default_value = ior
    if transmission:
        bsdf.inputs["Transmission Weight"].default_value = transmission
    if coat:
        bsdf.inputs["Coat Weight"].default_value = coat
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
    if noise_bump > 0:
        tex = nt.nodes.new("ShaderNodeTexNoise")
        tex.inputs["Scale"].default_value = noise_scale
        tex.inputs["Detail"].default_value = 8.0
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = noise_bump
        nt.links.new(tex.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    MATS[name] = m
    return m


def setmat(obj, m):
    obj.data.materials.clear()
    obj.data.materials.append(m)
    return obj


def smooth(obj):
    if obj.type == "MESH":
        for p in obj.data.polygons:
            p.use_smooth = True
    return obj


def box(name, size, loc, m=None, bevel=0.0, segs=3, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width = bevel
        b.segments = segs
        b.limit_method = "ANGLE"
        smooth(o)
    if m:
        setmat(o, m)
    return o


def cyl(name, r, depth, loc, rot=(0, 0, 0), m=None, verts=32):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc,
                                        rotation=rot, vertices=verts)
    o = bpy.context.object
    o.name = name
    smooth(o)
    # keep caps flat looking
    for p in o.data.polygons:
        if len(p.vertices) > 4:
            p.use_smooth = False
    if m:
        setmat(o, m)
    return o


def curve(name, pts, radius, m=None, flat=False):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = "AUTO"
        bp.handle_right_type = "AUTO"
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    cu.use_fill_caps = True
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    if flat:
        o.scale = (1, 1, 1)
    if m:
        o.data.materials.append(m)
    return o


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    o = bpy.context.object
    o.name = name
    return o


def boolean_cut(target, cutter, transfer=True):
    mod = target.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = cutter
    mod.solver = "EXACT"
    try:
        mod.material_mode = "TRANSFER" if transfer else "INDEX"
    except Exception:
        pass
    bpy.context.view_layer.objects.active = target
    # keep bevel after the cut
    if "bevel" in target.modifiers:
        bpy.ops.object.modifier_move_to_index(modifier="cut", index=0)
    bpy.ops.object.modifier_apply(modifier="cut")
    bpy.data.objects.remove(cutter, do_unlink=True)


def parent_keep(child, parent):
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()


def empty(name, loc):
    o = bpy.data.objects.new(name, None)
    o.location = loc
    bpy.context.collection.objects.link(o)
    return o


# ----------------------------------------------------------------------------
# materials
# ----------------------------------------------------------------------------
def build_materials():
    mat("body", (0.045, 0.046, 0.05), metallic=0.55, rough=0.38)
    mat("steel", (0.72, 0.72, 0.73), metallic=1.0, rough=0.28)
    mat("chrome", (0.9, 0.9, 0.9), metallic=1.0, rough=0.12)
    mat("enamel", (0.10, 0.09, 0.085), metallic=0.2, rough=0.45)
    mat("glass", (0.55, 0.56, 0.58), rough=0.03, transmission=1.0, ior=1.5)
    mat("glass_clay", (0.85, 0.9, 0.95), rough=0.05, transmission=1.0, ior=1.2)
    mat("knob", (0.03, 0.03, 0.03), rough=0.35, coat=0.3)
    mat("knob_mark", (0.9, 0.9, 0.9), rough=0.4)
    mat("element_on", (0.3, 0.1, 0.05), rough=0.3, emission=(1.0, 0.34, 0.06), strength=14.0)
    mat("element_off", (0.12, 0.1, 0.1), metallic=0.4, rough=0.35)
    mat("crumb", (0.80, 0.55, 0.26), rough=0.85, noise_bump=0.35, noise_scale=320)
    mat("crust", (0.36, 0.18, 0.07), rough=0.7, noise_bump=0.2, noise_scale=150)
    mat("raw_crumb", (0.93, 0.88, 0.76), rough=0.9, noise_bump=0.35, noise_scale=320)
    mat("tile", (0.93, 0.93, 0.92), rough=0.55)
    mat("braid", (0.78, 0.66, 0.45), rough=0.9, noise_bump=0.4, noise_scale=900)
    mat("alu", (0.75, 0.76, 0.78), metallic=1.0, rough=0.35)
    mat("alu_polish", (0.92, 0.92, 0.93), metallic=1.0, rough=0.08)
    mat("pcb_green", (0.02, 0.22, 0.08), rough=0.45, coat=0.4)
    mat("pcb_blue", (0.02, 0.08, 0.30), rough=0.45, coat=0.4)
    mat("chip", (0.03, 0.03, 0.035), rough=0.4)
    mat("gold", (0.95, 0.72, 0.30), metallic=1.0, rough=0.2)
    mat("black_plastic", (0.02, 0.02, 0.022), rough=0.55)
    mat("white_plastic", (0.88, 0.88, 0.86), rough=0.4)
    mat("smoked", (0.08, 0.08, 0.09), rough=0.1, transmission=0.85, ior=1.5)
    mat("led_white", (1, 1, 1), emission=(1.0, 0.97, 0.92), strength=6.0)
    mat("led_green", (0.1, 1.0, 0.3), emission=(0.1, 1.0, 0.3), strength=20.0)
    mat("lens", (0.01, 0.01, 0.012), rough=0.05, coat=1.0)
    mat("wire_red", (0.75, 0.05, 0.04), rough=0.5)
    mat("wire_black", (0.02, 0.02, 0.02), rough=0.5)
    mat("wire_yellow", (0.9, 0.7, 0.05), rough=0.5)
    mat("wire_blue", (0.05, 0.25, 0.8), rough=0.5)
    mat("wire_green", (0.1, 0.6, 0.2), rough=0.5)
    mat("wire_white", (0.9, 0.9, 0.9), rough=0.5)
    mat("cable_grey", (0.35, 0.35, 0.37), rough=0.6)
    mat("counter", (0.55, 0.42, 0.30), rough=0.45, noise_bump=0.05, noise_scale=40)
    mat("wall", (0.86, 0.85, 0.82), rough=0.8)
    mat("print_orange", (0.95, 0.42, 0.10), rough=0.6)
    mat("gpu_shroud", (0.10, 0.10, 0.11), metallic=0.7, rough=0.3)
    mat("gpu_accent", (0.85, 0.66, 0.30), metallic=1.0, rough=0.25)
    # clay set
    mat("clay", (0.78, 0.77, 0.75), rough=0.65)
    mat("clay_dark", (0.45, 0.45, 0.46), rough=0.6)
    mat("accent", (0.95, 0.45, 0.10), rough=0.45)
    mat("accent2", (0.12, 0.55, 0.62), rough=0.45)


# ----------------------------------------------------------------------------
# geometry: kitchen, windowed toaster, TOASTER-400 kit
# ----------------------------------------------------------------------------
# Toaster long axis = X. Windows face -Y (front, user side) and +Y (wall side).
TL, TW, TH = 0.40, 0.18, 0.225          # toaster length, width, height (Magimix-class size)
END = 0.05                              # end block thickness
GLZ = (0.032, 0.198)                    # window z range
SLOT = (0.262, 0.042)                   # slot length (x) and width (y)
BREAD_X = (-0.066, 0.066)
BREAD = dict(w=0.110, t=0.013, h=0.108, z0=0.046)
BASE = dict(x0=-0.245, x1=0.245, y0=-0.335, y1=0.235, t=0.012)
VISOR_Y = -0.205                        # back face of the visor (toaster side)
REAR_Y = 0.205
POD = Vector((0.335, -0.02, 0.0))
WALL_Y = 0.33
SOCKET = Vector((0.40, WALL_Y, 0.19))
TEX_DIR = ""                            # set in main()


def tex_emission(name, path, strength=3.0):
    if name in MATS:
        return MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.interpolation = "Closest"
    tx.image = bpy.data.images.load(path)
    em.inputs["Strength"].default_value = strength
    nt.links.new(tx.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    MATS[name] = m
    return m


def look_rotation(src, dst):
    d = (Vector(dst) - Vector(src)).normalized()
    return d.to_track_quat("-Z", "Y").to_euler()


def plane(name, size, loc, rot, m):
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = (size[0], size[1], 1)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    setmat(o, m)
    return o


def build_kitchen():
    c = box("countertop", (3.0, 1.6, 0.04), (0.1, 0.0, -0.02), MATS["counter"], bevel=0.004)
    w = box("wall", (3.0, 0.02, 1.4), (0.1, WALL_Y + 0.01, 0.7), MATS["wall"])
    return [c, w]


def build_toaster(bread="toast", elements_on=True, bread_lift=0.0):
    o = []
    z_feet = BASE["t"] + 0.008                    # toaster stands on the base plate
    def Z(z):
        return z_feet + z
    # end blocks
    for sgn, nm in ((-1, "end_lever"), (1, "end_ctrl")):
        x = sgn * (TL / 2 - END / 2)
        e = box(nm, (END, TW, TH), (x, 0, Z(TH / 2)), MATS["steel"], bevel=0.016, segs=5)
        o.append(tag(e, "toaster"))
    # top shell with the slot (boolean)
    top = box("top_shell", (TL - 2 * END + 0.004, TW, 0.026), (0, 0, Z(TH - 0.013)), MATS["steel"], bevel=0.005)
    cut = box("slot_cut", (SLOT[0], SLOT[1], 0.06), (0, 0, Z(TH - 0.013)), MATS["enamel"])
    boolean_cut(top, cut)
    o.append(tag(top, "toaster"))
    # plinth + crumb tray lip
    pl = box("plinth", (TL - 2 * END + 0.004, TW, 0.032), (0, 0, Z(0.016)), MATS["body"], bevel=0.004)
    tray = box("crumb_tray", (0.06, 0.004, 0.012), (0.10, -TW / 2 - 0.002, Z(0.014)), MATS["black_plastic"], bevel=0.002)
    o += [tag(pl, "toaster"), tag(tray, "toaster")]
    # double-glazed windows (two panes each side) + thin frames
    for side in (-1, 1):
        for k, inset in enumerate((0.0, 0.007)):
            g = box(f"glass_{side}_{k}", (TL - 2 * END + 0.002, 0.004, GLZ[1] - GLZ[0]),
                    (0, side * (TW / 2 - 0.004 - inset), Z((GLZ[0] + GLZ[1]) / 2)), MATS["glass"])
            o.append(tag(g, "toaster", "glass"))
    # feet
    for x in (-0.17, 0.17):
        for y in (-0.06, 0.06):
            o.append(tag(cyl("tfoot", 0.010, 0.008, (x, y, BASE["t"] + 0.004), m=MATS["black_plastic"]), "toaster"))
    # lever on the left end, browning dial + buttons on the right end
    slit = box("lever_slit", (0.004, 0.012, 0.12), (-TL / 2 - 0.0005, 0, Z(0.13)), MATS["chip"])
    lev = box("lever", (0.030, 0.034, 0.016), (-TL / 2 - 0.016, 0, Z(0.20 - 0.10 * (1 if bread_lift == 0 else 0))),
              MATS["black_plastic"], bevel=0.006)
    dial = cyl("dial", 0.016, 0.012, (TL / 2 + 0.006, 0.0, Z(0.15)), rot=(0, math.pi / 2, 0), m=MATS["knob"])
    o += [tag(slit, "toaster"), tag(lev, "toaster"), tag(dial, "toaster")]
    for i, zz in enumerate((0.09, 0.065, 0.04)):
        b = cyl(f"btn{i}", 0.006, 0.006, (TL / 2 + 0.002, 0.0, Z(zz)), rot=(0, math.pi / 2, 0), m=MATS["chip"], verts=16)
        o.append(tag(b, "toaster"))
    # four quartz elements in the corners (inside the glass box)
    em = MATS["element_on"] if elements_on else MATS["element_off"]
    for y in (-0.062, 0.062):
        for zz in (0.050, 0.182):
            e = cyl("quartz", 0.0058, TL - 2 * END - 0.02, (0, y, Z(zz)), rot=(0, math.pi / 2, 0), m=em, verts=24)
            o.append(tag(e, "toaster", "elements"))
            refl = box("reflector", (TL - 2 * END - 0.02, 0.016, 0.0015),
                       (0, y * 1.18, Z(zz + (0.012 if zz > 0.1 else -0.012))), MATS["chrome"],
                       rot=(math.copysign(0.6, y) * (1 if zz > 0.1 else -1), 0, 0))
            o.append(tag(refl, "toaster"))
    # bread guides (vertical wires either side of the slot centre plane)
    guides = []
    for x in [-0.12 + i * 0.024 for i in range(11)]:
        for y in (-0.014, 0.014):
            guides.append(cyl("guide", 0.0012, 0.12, (x, y, Z(0.11)), m=MATS["chrome"], verts=8))
    o.append(tag(join(guides, "bread_guides"), "toaster"))
    # bread (standing in the slot)
    for i, x in enumerate(BREAD_X):
        zc = Z(BREAD["z0"] + BREAD["h"] / 2) + bread_lift
        crust = box(f"crust{i}", (BREAD["w"], BREAD["t"], BREAD["h"]), (x, 0, zc), MATS["crust"], bevel=0.013, segs=5)
        top_m = MATS["crumb"] if bread == "toast" else MATS["raw_crumb"]
        f1 = box(f"crumbF{i}", (BREAD["w"] - 0.012, 0.002, BREAD["h"] - 0.012), (x, -BREAD["t"] / 2 - 0.0002, zc), top_m, bevel=0.010, segs=5)
        f2 = box(f"crumbB{i}", (BREAD["w"] - 0.012, 0.002, BREAD["h"] - 0.012), (x, BREAD["t"] / 2 + 0.0002, zc), top_m, bevel=0.010, segs=5)
        o += [tag(crust, "bread"), tag(f1, "bread"), tag(f2, "bread")]
    return o


def build_base():
    b = BASE
    p = box("base_plate", (b["x1"] - b["x0"], b["y1"] - b["y0"], b["t"]),
            ((b["x0"] + b["x1"]) / 2, (b["y0"] + b["y1"]) / 2, b["t"] / 2), MATS["base"], bevel=0.008, segs=4)
    return [tag(p, "base")]


def cam_module(name, at, look_dir_y, parent_group):
    """Camera + polished heat shield + fan, looking along +/-Y."""
    objs = []
    s = look_dir_y
    shield = box(f"{name}_shield", (0.07, 0.0016, 0.05), (at.x, at.y + s * 0.006, at.z), MATS["alu_polish"], bevel=0.0006)
    hole = cyl(f"{name}_aperture", 0.007, 0.0022, (at.x, at.y + s * 0.0062, at.z), rot=(math.pi / 2, 0, 0), m=MATS["lens"])
    pcb = box(f"{name}_pcb", (0.025, 0.0012, 0.024), (at.x, at.y - s * 0.004, at.z), MATS["pcb_green"])
    lens = cyl(f"{name}_lens", 0.0045, 0.008, (at.x, at.y + s * 0.0005, at.z), rot=(math.pi / 2, 0, 0), m=MATS["lens"])
    fan = box(f"{name}_fan", (0.030, 0.010, 0.030), (at.x, at.y - s * 0.014, at.z), MATS["black_plastic"], bevel=0.002)
    for ob in (shield, hole, pcb, lens, fan):
        objs.append(tag(ob, parent_group))
    return objs


def build_visor():
    """Front 'face': one 6.67in AMOLED (154.6 x 69.6 mm active area, DFRobot
    DFR1262 class) behind a black glass face plate; camera + polished heat
    shield + LED bars on the side facing the window."""
    objs = []
    y_back, depth = VISOR_Y, 0.030
    yc = y_back - depth / 2
    zc = 0.150
    for x in (-0.105, 0.105):
        p = box("visor_post", (0.014, 0.014, zc - 0.04), (x, yc, BASE["t"] + (zc - 0.04) / 2), MATS["kit"], bevel=0.003)
        objs.append(tag(p, "visor"))
    shell = box("visor_shell", (0.235, depth, 0.100), (0, yc, zc), MATS["kit"], bevel=0.016, segs=6)
    face = box("face_glass", (0.205, 0.004, 0.084), (0, y_back - depth - 0.001, zc), MATS["face_glass"], bevel=0.010, segs=6)
    hood = box("visor_hood", (0.215, 0.050, 0.006), (0, y_back + 0.022, zc + 0.050), MATS["kit"], bevel=0.003)
    objs += [tag(shell, "visor"), tag(face, "visor"), tag(hood, "visor")]
    scr = plane("amoled_screen", (0.15456, 0.069552), (0, y_back - depth - 0.0034, zc + 0.002), (math.pi / 2, 0, 0),
                MATS["face_toasting"])
    objs.append(tag(scr, "visor", "oled"))
    objs += cam_module("front_cam", Vector((0.0, y_back + 0.002, zc - 0.004)), +1, "visor_cam")
    for x in (-0.068, 0.068):
        lb = box("led_bar", (0.075, 0.010, 0.008), (x, y_back + 0.030, zc + 0.058), MATS["alu"], bevel=0.002)
        ls = box("led_strip", (0.070, 0.002, 0.005), (x, y_back + 0.0355, zc + 0.056), MATS["led_white"], rot=(0.5, 0, 0))
        objs += [tag(lb, "visor_cam"), tag(ls, "visor_cam")]
    return objs


def build_rear_cam():
    objs = []
    post = box("rear_post", (0.016, 0.016, 0.125), (0.0, REAR_Y + 0.02, BASE["t"] + 0.0625), MATS["kit"], bevel=0.003)
    head = box("rear_head", (0.09, 0.03, 0.07), (0.0, REAR_Y + 0.017, 0.148), MATS["kit"], bevel=0.010)
    objs += [tag(post, "rear"), tag(head, "rear")]
    objs += cam_module("rear_cam", Vector((0.0, REAR_Y, 0.140)), -1, "rear")
    lb = box("rear_led", (0.08, 0.010, 0.008), (0.0, REAR_Y - 0.002, 0.192), MATS["led_white"])
    objs.append(tag(lb, "rear"))
    return objs


def build_pod(lid=True, explode=0.0):
    objs = []
    w, d, h = 0.115, 0.15, 0.07
    base = box("pod_base", (w, d, h * 0.62), (POD.x, POD.y, h * 0.31), MATS["kit"], bevel=0.010)
    objs.append(tag(base, "pod"))
    if lid:
        lid_o = box("pod_lid", (w, d, h * 0.40), (POD.x, POD.y, h * 0.80 + explode), MATS["smoked"], bevel=0.010)
        objs.append(tag(lid_o, "pod", "pod_lid"))
        b1 = cyl("btn_toast", 0.016, 0.010, (POD.x - 0.018, POD.y - 0.030, h + 0.004 + explode), m=MATS["btn_orange"])
        b2 = cyl("btn_ack", 0.010, 0.008, (POD.x + 0.025, POD.y - 0.035, h + 0.003 + explode), m=MATS["chip"])
        objs += [tag(b1, "pod", "pod_lid"), tag(b2, "pod", "pod_lid")]
    for i in range(5):
        v = box("pod_vent", (0.0015, 0.09, 0.004), (POD.x + w / 2 + 0.0002, POD.y, 0.012 + i * 0.006), MATS["chip"])
        objs.append(tag(v, "pod"))
    pi = build_pi(Vector((POD.x, POD.y, h * 0.62 + 0.002 + explode * 0.5)), minimal=True)
    for ob in pi:
        tag(ob, "pod")
    objs += pi
    return objs


def build_pi(origin, scale=1.0, minimal=False):
    """Generic SBC in the Pi 5 footprint (85 x 56 mm), rotated 90 deg to fit the pod. No logos."""
    s = scale
    o = []
    rot = Vector  # alias
    def P(x, y, z):
        return origin + Vector((y * s, x * s, z * s)) if minimal else origin + Vector((x * s, y * s, z * s))
    def S(a, b, c):
        return (b * s, a * s, c * s) if minimal else (a * s, b * s, c * s)
    o.append(box("pi_pcb", S(0.085, 0.056, 0.0016), P(0, 0, 0.0008), MATS["pcb_green"], bevel=0.0015 * s))
    o.append(box("pi_soc", S(0.016, 0.016, 0.002), P(-0.010, 0.002, 0.0026), MATS["chip"]))
    o.append(box("pi_ram", S(0.012, 0.014, 0.0016), P(0.010, 0.002, 0.0024), MATS["chip"]))
    o.append(box("pi_eth", S(0.021, 0.016, 0.0135), P(0.034, -0.019, 0.0084), MATS["steel"]))
    o.append(box("pi_usb1", S(0.017, 0.013, 0.016), P(0.035, 0.002, 0.0096), MATS["steel"]))
    o.append(box("pi_usb2", S(0.017, 0.013, 0.016), P(0.035, 0.020, 0.0096), MATS["steel"]))
    o.append(box("pi_header_base", S(0.051, 0.005, 0.0025), P(-0.004, -0.0245, 0.003), MATS["black_plastic"]))
    if not minimal:
        pins = []
        for i in range(20):
            for j in range(2):
                pins.append(box("pin", S(0.00064, 0.00064, 0.0085),
                                P(-0.0281 + i * 0.00254, -0.0258 + j * 0.00254, 0.0059), MATS["gold"]))
        o.append(join(pins, "pi_pins"))
    o.append(box("pi_cooler", S(0.034, 0.032, 0.006), P(-0.004, 0.006, 0.0062), MATS["alu"], bevel=0.001 * s))
    o.append(cyl("pi_cooler_fan", 0.011 * s, 0.0065 * s, P(-0.004, 0.006, 0.0068), m=MATS["black_plastic"]))
    o.append(box("pi_csi0", S(0.003, 0.017, 0.003), P(0.020, 0.006, 0.003), MATS["black_plastic"]))
    o.append(box("pi_csi1", S(0.003, 0.017, 0.003), P(0.024, 0.006, 0.003), MATS["black_plastic"]))
    return o


def build_thermocouple():
    bead = Vector((0.126, 0.0, BASE["t"] + 0.008 + 0.198))
    pts = [bead, bead + Vector((0.0, 0.0, 0.035)), Vector((0.16, 0.0, 0.262)),
           Vector((0.235, -0.01, 0.20)), Vector((0.27, -0.02, 0.09)), Vector((POD.x - 0.05, POD.y, 0.05))]
    w = curve("thermocouple", pts, 0.0012, MATS["braid"])
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.0028, location=bead, segments=16, ring_count=8)
    bo = bpy.context.object
    bo.name = "tc_bead"
    setmat(bo, MATS["chip"])
    clip = box("tc_clip", (0.012, 0.010, 0.004), (0.126, 0.0, BASE["t"] + 0.008 + TH + 0.002), MATS["steel"])
    return [tag(w, "thermo"), tag(bo, "thermo"), tag(clip, "thermo")]


def build_plug():
    objs = []
    plate = box("socket_plate", (0.16, 0.010, 0.085), (SOCKET.x + 0.04, SOCKET.y - 0.005, SOCKET.z), MATS["white_plastic"], bevel=0.006)
    plug = box("smart_plug", (0.046, 0.072, 0.046), (SOCKET.x, SOCKET.y - 0.046, SOCKET.z), MATS["white_plastic"], bevel=0.012, segs=6)
    ring = cyl("plug_led_ring", 0.009, 0.0016, (SOCKET.x, SOCKET.y - 0.0828, SOCKET.z + 0.008),
               rot=(math.pi / 2, 0, 0), m=MATS["led_green"], verts=24)
    objs += [tag(plate, "plug"), tag(plug, "plug"), tag(ring, "plug")]
    head = box("toaster_plug_head", (0.034, 0.026, 0.034), (SOCKET.x, SOCKET.y - 0.095, SOCKET.z), MATS["black_plastic"], bevel=0.008)
    cord = curve("toaster_cord",
                 [Vector((0.17, 0.09, 0.03)), Vector((0.20, 0.20, 0.016)), Vector((0.30, 0.27, 0.012)),
                  Vector((SOCKET.x, SOCKET.y - 0.14, 0.07)), Vector((SOCKET.x, SOCKET.y - 0.108, SOCKET.z - 0.002))],
                 0.0032, MATS["wire_black"])
    psu = box("pi_psu", (0.040, 0.030, 0.055), (SOCKET.x + 0.085, SOCKET.y - 0.018, SOCKET.z), MATS["white_plastic"], bevel=0.008)
    usb = curve("usbc", [Vector((SOCKET.x + 0.085, SOCKET.y - 0.035, SOCKET.z - 0.025)), Vector((SOCKET.x + 0.09, SOCKET.y - 0.08, 0.02)),
                         Vector((0.42, 0.06, 0.008)), Vector((POD.x + 0.04, POD.y + 0.075, 0.02))], 0.0022, MATS["wire_white"])
    objs += [tag(head, "plug"), tag(cord, "plug", "cords"), tag(psu, "plug_psu"), tag(usb, "plug_psu", "cords")]
    return objs


def build_cables():
    objs = []
    rib = curve("csi_front", [Vector((0.10, VISOR_Y - 0.008, 0.12)), Vector((0.12, VISOR_Y - 0.010, 0.06)),
                              Vector((0.24, -0.15, 0.02)), Vector((POD.x - 0.045, POD.y - 0.05, 0.03))], 0.0016, MATS["cable_grey"])
    rib2 = curve("csi_rear", [Vector((0.0, REAR_Y + 0.03, 0.12)), Vector((0.10, REAR_Y + 0.03, 0.02)),
                              Vector((0.26, 0.15, 0.016)), Vector((POD.x - 0.03, POD.y + 0.06, 0.03))], 0.0016, MATS["cable_grey"])
    objs += [tag(rib, "cables"), tag(rib2, "cables")]
    return objs


# ----------------------------------------------------------------------------
# separate set pieces
# ----------------------------------------------------------------------------
def build_electronics_set(origin):
    objs = []
    objs.append(box("work_mat", (0.34, 0.24, 0.002), origin + Vector((0.04, 0.02, 0.001)), MATS["enamel"]))
    pi_o = origin + Vector((0.0, 0.0, 0.002))
    objs += build_pi(pi_o, minimal=False)
    # MAX31855 breakout
    bo = origin + Vector((0.105, -0.030, 0.002))
    objs.append(box("max_pcb", (0.032, 0.022, 0.0016), bo + Vector((0, 0, 0.0008)), MATS["pcb_blue"], bevel=0.001))
    objs.append(box("max_chip", (0.005, 0.004, 0.0015), bo + Vector((0.002, 0.0, 0.0024)), MATS["chip"]))
    objs.append(box("max_term", (0.009, 0.010, 0.009), bo + Vector((0.012, 0.0, 0.0061)), MATS["wire_blue"], bevel=0.0008))
    # the 6.67in flexible AMOLED (1.2 mm module), its FPC and the MIPI-to-HDMI driver board
    so = origin + Vector((0.118, 0.088, 0.0028))
    objs.append(box("amoled_mod", (0.16256, 0.07446, 0.0012), so, MATS["chip"], bevel=0.0006))
    objs.append(plane("amoled_scr", (0.15456, 0.069552), so + Vector((0, 0, 0.00065)), (0, 0, 0), MATS["face_happy"]))
    objs.append(box("amoled_fpc", (0.018, 0.012, 0.0003), origin + Vector((0.070, 0.046, 0.0025)), MATS["fpc"]))
    do = origin + Vector((0.070, 0.026, 0.0028))
    objs.append(box("drv_pcb", (0.046, 0.030, 0.0016), do, MATS["chip"], bevel=0.001))
    objs.append(box("drv_ic", (0.010, 0.010, 0.0012), do + Vector((0.006, 0.002, 0.0014)), MATS["chip"]))
    objs.append(box("drv_hdmi", (0.0075, 0.007, 0.0032), do + Vector((-0.019, -0.006, 0.0024)), MATS["steel"]))
    objs.append(box("drv_usb", (0.0075, 0.0055, 0.0028), do + Vector((-0.019, 0.007, 0.0022)), MATS["steel"]))
    objs.append(box("pi_hdmi0", (0.0065, 0.0075, 0.003), pi_o + Vector((-0.0167, 0.0265, 0.003)), MATS["steel"]))
    # MOSFET LED driver + buzzer
    objs.append(box("mosfet", (0.020, 0.016, 0.0016), origin + Vector((0.165, -0.035, 0.003)), MATS["pcb_blue"], bevel=0.001))
    objs.append(cyl("buzzer", 0.006, 0.009, origin + Vector((0.140, -0.065, 0.006)), m=MATS["chip"]))
    # jumpers: SPI0 to the MAX31855
    cols = ["wire_red", "wire_black", "wire_yellow", "wire_green", "wire_blue"]
    for i, c in enumerate(cols):
        st = pi_o + Vector(((-0.0281 + (i * 2 + 4) * 0.00254), -0.0258, 0.012))
        en = bo + Vector((-0.013, -0.006 + i * 0.0025, 0.004))
        objs.append(curve(f"j{i}", [st, (st + en) / 2 + Vector((0, -0.03 - 0.004 * i, 0.03)), en], 0.0007, MATS[c]))
    # micro-HDMI 0 -> driver HDMI in, Pi USB-A -> driver 5 V
    objs.append(curve("hdmi_cable", [pi_o + Vector((-0.0167, 0.031, 0.003)), pi_o + Vector((-0.012, 0.060, 0.010)),
                                     do + Vector((-0.050, -0.002, 0.012)), do + Vector((-0.0235, -0.006, 0.0024))], 0.0022, MATS["cable_grey"]))
    objs.append(curve("drv_5v", [pi_o + Vector((0.0435, 0.020, 0.0096)), pi_o + Vector((0.052, 0.024, 0.010)),
                                 do + Vector((-0.032, 0.012, 0.008)), do + Vector((-0.0225, 0.007, 0.0022))], 0.0012, MATS["wire_black"]))
    objs.append(curve("tc_lead", [bo + Vector((0.016, 0.0, 0.006)), bo + Vector((0.05, -0.01, 0.006)),
                                  origin + Vector((0.20, -0.08, 0.004)), origin + Vector((0.12, -0.10, 0.004))], 0.0011, MATS["braid"]))
    objs.append(curve("csi_a", [pi_o + Vector((0.020, 0.006, 0.005)), pi_o + Vector((0.03, 0.06, 0.02)),
                                origin + Vector((-0.04, 0.11, 0.003))], 0.0016, MATS["cable_grey"]))
    for ob in objs:
        tag(ob, "elec_set")
    return objs


def build_h100_set(origin):
    objs = []
    L, H, T = 0.268, 0.111, 0.038
    objs.append(box("gpu_shroud", (L, T, H), origin + Vector((0, 0, H / 2 + 0.01)), MATS["gpu_shroud"], bevel=0.004))
    objs.append(box("gpu_strip", (L * 0.9, T + 0.0006, 0.008), origin + Vector((0, 0, H + 0.002)), MATS["gpu_accent"]))
    objs.append(box("gpu_bracket", (0.002, T + 0.004, H + 0.01), origin + Vector((-L / 2 - 0.002, 0, H / 2 + 0.008)), MATS["steel"]))
    objs.append(box("gpu_pcie", (0.09, 0.002, 0.012), origin + Vector((-0.03, 0, 0.004)), MATS["gold"]))
    duct = box("duct", (0.08, T + 0.012, H * 0.85), origin + Vector((L / 2 + 0.042, 0, H / 2 + 0.01)), MATS["print_orange"], bevel=0.012)
    noz = box("nozzle", (0.07, 0.03, 0.024), origin + Vector((L / 2 + 0.105, 0, 0.032)), MATS["print_orange"], bevel=0.008)
    objs += [duct, noz]
    for i in range(7):
        objs.append(cyl("mini_rack", 0.0012, 0.10, origin + Vector((L / 2 + 0.19 + (i - 3) * 0.014, 0, 0.022)),
                        rot=(math.pi / 2, 0, 0), m=MATS["chrome"], verts=8))
    objs.append(box("h_crust", (0.10, 0.092, 0.011), origin + Vector((L / 2 + 0.19, 0, 0.0295)), MATS["crust"], bevel=0.011, segs=5))
    objs.append(box("h_crumb", (0.088, 0.080, 0.0025), origin + Vector((L / 2 + 0.19, 0, 0.0345)), MATS["raw_crumb"], bevel=0.009, segs=5))
    objs.append(box("desk", (1.2, 0.8, 0.02), origin + Vector((0.1, 0.1, -0.01)), MATS["enamel"]))
    for ob in objs:
        tag(ob, "h100_set")
    return objs


# ----------------------------------------------------------------------------
# world, lights, camera, render settings
# ----------------------------------------------------------------------------
def setup_world(strength=0.35, color=(0.80, 0.82, 0.86)):
    w = bpy.data.worlds.new("world")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*color, 1.0)
    bg.inputs["Strength"].default_value = strength


def area_light(name, loc, target, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, "AREA")
    ld.energy = energy
    ld.size = size
    ld.color = color
    lo = bpy.data.objects.new(name, ld)
    lo.location = loc
    lo.rotation_euler = look_rotation(Vector(loc), Vector(target))
    bpy.context.collection.objects.link(lo)
    return lo


def setup_lights(center=Vector((0.05, 0.0, 0.12)), key=50.0):
    c = center
    area_light("key", c + Vector((-0.9, -0.9, 1.0)), c, key, 0.9, (1.0, 0.97, 0.93))
    area_light("fill", c + Vector((1.1, -0.8, 0.5)), c, key * 0.35, 1.2, (0.92, 0.95, 1.0))
    area_light("rim", c + Vector((0.3, 0.9, 1.1)), c, key * 0.40, 0.8)


def make_camera(name, loc, target, lens=50.0):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    co = bpy.data.objects.new(name, cd)
    co.location = loc
    co.rotation_euler = look_rotation(Vector(loc), Vector(target))
    bpy.context.collection.objects.link(co)
    return co


def render_settings(res, samples, preview):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = 8 if preview else samples
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.05 if preview else 0.03
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPENIMAGEDENOISE"
    sc.cycles.max_bounces = 8
    sc.cycles.diffuse_bounces = 3
    sc.cycles.glossy_bounces = 4
    sc.cycles.transmission_bounces = 8
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 35 if preview else 100
    sc.render.image_settings.file_format = "PNG"
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Base Contrast"
    sc.render.use_persistent_data = True


def project(cam, pts):
    sc = bpy.context.scene
    out = []
    for p in pts:
        v = world_to_camera_view(sc, cam, Vector(p))
        out.append([round(v.x, 4), round(1.0 - v.y, 4)])
    return out


def apply_clay(highlight, secondary=(), keep=("oled",)):
    saved = {}
    hl, sec = set(), set()
    kept = set()
    for g in keep:
        kept.update(GROUPS.get(g, []))
    for g in highlight:
        hl.update(GROUPS.get(g, []))
    for g in secondary:
        sec.update(GROUPS.get(g, []))
    for ob in bpy.data.objects:
        if ob.type not in ("MESH", "CURVE", "FONT") or ob.data is None:
            continue
        saved[ob.name] = list(ob.data.materials)
        if ob.name.startswith(("countertop", "wall")) or ob in kept:
            continue
        if ob in hl:
            m = MATS["accent"]
        elif ob in sec:
            m = MATS["accent2"]
        elif ob in GROUPS.get("glass", []):
            m = MATS["glass_clay"]
        elif ob.name.startswith(("dial", "btn", "tfoot", "lever", "chip", "pi_soc", "oled_bezel")):
            m = MATS["clay_dark"]
        else:
            m = MATS["clay"]
        ob.data.materials.clear()
        ob.data.materials.append(m)
    return saved


def restore(saved):
    for name, mats in saved.items():
        ob = bpy.data.objects.get(name)
        if ob is None:
            continue
        ob.data.materials.clear()
        for m in mats:
            ob.data.materials.append(m)


def set_visible(groups, visible):
    for g in list(groups):
        for ob in GROUPS.get(g, []):
            ob.hide_render = not visible


def do_render(cam, path):
    sc = bpy.context.scene
    sc.camera = cam
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    print("RENDERED", path, flush=True)


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="report/renders")
    ap.add_argument("--tex", default="report/renders")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--only", default="")
    args = ap.parse_args(argv)
    os.makedirs(args.out, exist_ok=True)
    only = set(filter(None, args.only.split(",")))
    want = lambda n: (not only) or (n in only)
    apath = os.path.join(args.out, "anchors.json")
    anchors = json.load(open(apath)) if os.path.exists(apath) else {}

    reset()
    build_materials()
    mat("kit", (0.035, 0.037, 0.042), rough=0.5)                   # printed ASA, graphite
    mat("base", (0.07, 0.07, 0.08), metallic=0.6, rough=0.35)      # aluminium plate, black anodised
    mat("btn_orange", (0.95, 0.40, 0.08), rough=0.35, coat=0.5)
    mat("face_glass", (0.0015, 0.0015, 0.002), rough=0.22, coat=0.25)
    mat("fpc", (0.55, 0.28, 0.04), rough=0.35, coat=0.4)              # polyimide flex
    tex_emission("face_toasting", os.path.abspath(os.path.join(args.tex, "tex_face_toasting.png")), 7.0)
    tex_emission("face_happy", os.path.abspath(os.path.join(args.tex, "tex_face_happy.png")), 7.0)
    setup_world()
    setup_lights()
    build_kitchen()
    build_base()
    build_toaster(bread="toast", elements_on=True)
    build_visor()
    build_rear_cam()
    build_pod()
    build_thermocouple()
    build_plug()
    build_cables()

    hero_cam = make_camera("cam_hero", (-0.50, -1.02, 0.44), (0.04, -0.03, 0.125), lens=50)
    if want("hero"):
        render_settings((1600, 1000), 64, args.preview)
        do_render(hero_cam, os.path.join(args.out, "hero.png"))
        z0 = BASE["t"] + 0.008
        hp = {
            "A": (-0.12, -TW / 2, z0 + 0.15),            # windowed toaster
            "B": (-0.050, VISOR_Y - 0.035, 0.152),        # AMOLED face
            "C": (0.0, VISOR_Y - 0.03, 0.198),            # front camera (behind the face)
            "D": (-0.20, -0.25, BASE["t"]),               # base plate
            "E": (POD.x, POD.y - 0.03, 0.075),            # electronics pod
            "F": (SOCKET.x, SOCKET.y - 0.08, SOCKET.z),   # smart plug
            "G": (0.18, 0.0, z0 + TH + 0.04),             # thermocouple
        }
        anchors["hero"] = dict(zip(hp.keys(), project(hero_cam, list(hp.values()))))
    side_cam = make_camera("cam_side", (0.95, -0.80, 0.42), (0.02, -0.02, 0.12), lens=52)
    if want("side"):
        render_settings((1600, 1000), 64, args.preview)
        do_render(side_cam, os.path.join(args.out, "side.png"))

    # clay assembly steps
    step_cam = make_camera("cam_step", (-0.72, -0.95, 0.62), (0.05, 0.0, 0.11), lens=44)
    top_cam = make_camera("cam_top", (0.55, -0.55, 0.75), (0.10, 0.0, 0.18), lens=44)
    steps = [
        ("step1", ["base"], [], ["thermo", "visor", "visor_cam", "oled", "rear", "pod", "cables", "plug", "plug_psu", "cords"], step_cam),
        ("step2", ["thermo"], ["pod"], ["visor", "visor_cam", "oled", "rear", "cables", "plug", "plug_psu", "cords"], top_cam),
        ("step3", ["rear"], [], ["visor", "visor_cam", "oled", "cables", "plug", "plug_psu", "cords"], top_cam),
        ("step4", ["visor", "visor_cam"], ["rear"], ["cables", "plug", "plug_psu", "cords"], step_cam),
        ("step5", ["cables", "pod"], ["thermo"], ["plug", "plug_psu", "cords"], step_cam),
        ("step6", ["plug", "cords"], ["plug_psu"], [], step_cam),
    ]
    for (name, hl, sec, hidden, cam) in steps:
        if not want(name):
            continue
        render_settings((1400, 900), 32, args.preview)
        set_visible(GROUPS.keys(), True)
        set_visible(hidden, False)
        saved = apply_clay(hl, sec)
        for e in GROUPS["elements"]:
            e.data.materials.clear()
            e.data.materials.append(MATS["clay_dark"])
        do_render(cam, os.path.join(args.out, f"{name}.png"))
        restore(saved)
    set_visible(GROUPS.keys(), True)

    # exploded view of the visor (the interesting new hardware)
    if want("exploded"):
        render_settings((1100, 1400), 48, args.preview)
        keep_groups = {"visor", "visor_cam", "oled"}
        for ob in bpy.data.objects:
            if ob.type in ("MESH", "CURVE", "FONT") and not ob.name.startswith(("countertop", "wall")):
                ob.hide_render = not any(ob in GROUPS.get(g, []) for g in keep_groups)
        # explode along +Y (toward the toaster), in assembly order
        order = [("face_glass", (-0.11, -0.055)), ("amoled_", (-0.065, 0.02)),
                 ("visor_shell", (0.0, 0.10)), ("visor_post", (0.0, 0.10)),
                 ("front_cam_fan", (0.05, 0.20)), ("front_cam_pcb", (0.08, 0.245)), ("front_cam_lens", (0.08, 0.245)),
                 ("front_cam_shield", (0.12, 0.29)), ("front_cam_aperture", (0.12, 0.29)),
                 ("led_bar", (0.17, 0.33)), ("led_strip", (0.17, 0.33)), ("visor_hood", (0.17, 0.33))]
        moved = []
        for ob in bpy.data.objects:
            for prefix, (dy, dz) in order:
                if ob.name.startswith(prefix):
                    dv = Vector((0.0, dy, dz))
                    ob.location = ob.location + dv
                    moved.append((ob, dv))
                    break
        saved = apply_clay(["visor_cam"], ["visor"], keep=("oled",))
        for ob in bpy.data.objects:
            if ob.name.startswith("face_glass"):
                ob.data.materials.clear()
                ob.data.materials.append(MATS["face_glass"])
        ex_cam = make_camera("cam_ex", (-0.80, VISOR_Y - 1.00, 0.52), (0.0, VISOR_Y + 0.03, 0.300), lens=72)
        do_render(ex_cam, os.path.join(args.out, "exploded.png"))
        pts = {
            "1": (0.10, VISOR_Y - 0.141, 0.150 - 0.055),            # face glass
            "2": (0.072, VISOR_Y - 0.099, 0.152 + 0.02),            # AMOLED face
            "3": (0.118, VISOR_Y - 0.015, 0.150 + 0.10),            # shell + posts
            "4": (0.015, VISOR_Y + 0.010, 0.146 + 0.20),            # fan
            "5": (0.014, VISOR_Y + 0.078, 0.146 + 0.245),           # camera board + lens
            "6": (0.036, VISOR_Y + 0.124, 0.146 + 0.29),            # heat shield
            "7": (0.106, VISOR_Y + 0.192, 0.150 + 0.058 + 0.33),    # LED bars + hood
        }
        anchors["exploded"] = dict(zip(pts.keys(), project(ex_cam, list(pts.values()))))
        restore(saved)
        for ob, dv in moved:
            ob.location = ob.location - dv
        for ob in bpy.data.objects:
            ob.hide_render = False

    if want("electronics"):
        o = Vector((3.0, 0.0, 0.0))
        build_electronics_set(o)
        ecam = make_camera("cam_elec", o + Vector((-0.06, -0.30, 0.30)), o + Vector((0.075, 0.005, 0.0)), lens=50)
        render_settings((1600, 1000), 48, args.preview)
        do_render(ecam, os.path.join(args.out, "electronics.png"))

    if want("h100"):
        o = Vector((-3.0, 0.0, 0.0))
        build_h100_set(o)
        hcam = make_camera("cam_h100", o + Vector((-0.12, -0.62, 0.34)), o + Vector((0.11, 0.0, 0.055)), lens=45)
        render_settings((1600, 900), 48, args.preview)
        do_render(hcam, os.path.join(args.out, "h100.png"))

    json.dump(anchors, open(apath, "w"), indent=1)
    print("DONE", flush=True)


if __name__ == "__main__":
    main()
