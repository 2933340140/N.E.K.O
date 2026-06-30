"""
tools/feixue_to_vrm.py  —  Headless Blender 5.1 pipeline: WuWa 绯雪 .uemodel -> feixue.vrm (VRM 1.0)

Run:
  D:\Blender\blender.exe --background --factory-startup --python tools/feixue_to_vrm.py

Builds a VRM 1.0 for N.E.K.O from the FModel-exported Wuthering Waves TaiDaoNv/绯雪 assets:
  - import .uemodel (skeleton + skinned meshes + 155 facial morph targets) via UEFormat
  - bind 7 diffuse (_D) + normal (_N) textures (game _D alpha = packed mask, do NOT use as opacity)
  - map Bip001 (3ds Max Biped) bones -> VRM humanoid skeleton
  - author VRM1 spring bones for hair / skirt / piao(ribbons) / chest chains (physics)
  - bind facial morphs -> VRM preset expressions (blink, aa/ih/ou/ee/oh visemes, 6 emotions)
  - export self-contained feixue.vrm

Addons (both already installed in this Blender):
  bl_ext.user_default.io_scene_ueformat   (UEFormat importer)
  bl_ext.blender_org.vrm                   (VRM Addon for Blender v4.3.0)
"""

import bpy
import sys
import math
from pathlib import Path

# ───────────────────────── paths ─────────────────────────
WUWA = Path(r"D:/work/wuwa/Client/Content/Aki/Character/Role/FemaleXL/TaiDaoNv")
MODEL_DIR = WUWA / "R2T1TaidaonvMd10011" / "Model"
UEMODEL = MODEL_DIR / "R2T1TaidaonvMd10011.uemodel"

OUT_DIR = Path(r"D:/work/airi/model-packs/wuwa-feixue")
OUT_VRM = OUT_DIR / "feixue.vrm"

DIFFUSE_SUFFIX = "_D"

# Size control: max texture dimension (game ships 4K; a desktop VRM needs far less),
# and the set of morphs to KEEP (everything referenced by an expression). All other
# shape keys are deleted before export — glTF stores DENSE per-vertex deltas per morph,
# so 161 morphs on a 60k-vert mesh is the dominant size cost.
MAX_TEX = 1024
TEX_MAX_OVERRIDE = {"Face01": 2048, "Eye01": 1024}  # face a bit sharper


def log(*a):
    print("[vrm]", *a, flush=True)


# ───────────────────────── Bip001 -> VRM1 humanoid bone map ─────────────────────────
# Key = snake_case attribute on ext.vrm1.humanoid.human_bones (matches addon property names);
# value = WuWa Bip001 bone name (exact, from uemodel BONES chunk).
# Fingers: WuWa Finger0=thumb, Finger1=index, Finger2=middle, Finger3=ring, Finger4=little;
#          segment base/01/02 = metacarpal-or-proximal / proximal-or-intermediate / distal.
HUMANOID_MAP = {
    # torso
    "hips": "Bip001Pelvis",
    "spine": "Bip001Spine",
    "chest": "Bip001Spine1",
    "upper_chest": "Bip001Spine2",
    "neck": "Bip001Neck",
    "head": "Bip001Head",
    # arms (L)
    "left_shoulder": "Bip001LClavicle",
    "left_upper_arm": "Bip001LUpperArm",
    "left_lower_arm": "Bip001LForearm",
    "left_hand": "Bip001LHand",
    # arms (R)
    "right_shoulder": "Bip001RClavicle",
    "right_upper_arm": "Bip001RUpperArm",
    "right_lower_arm": "Bip001RForearm",
    "right_hand": "Bip001RHand",
    # legs (L)
    "left_upper_leg": "Bip001LThigh",
    "left_lower_leg": "Bip001LCalf",
    "left_foot": "Bip001LFoot",
    "left_toes": "Bip001LToe0",
    # legs (R)
    "right_upper_leg": "Bip001RThigh",
    "right_lower_leg": "Bip001RCalf",
    "right_foot": "Bip001RFoot",
    "right_toes": "Bip001RToe0",
    # fingers (L)
    "left_thumb_metacarpal": "Bip001LFinger0",
    "left_thumb_proximal": "Bip001LFinger01",
    "left_thumb_distal": "Bip001LFinger02",
    "left_index_proximal": "Bip001LFinger1",
    "left_index_intermediate": "Bip001LFinger11",
    "left_index_distal": "Bip001LFinger12",
    "left_middle_proximal": "Bip001LFinger2",
    "left_middle_intermediate": "Bip001LFinger21",
    "left_middle_distal": "Bip001LFinger22",
    "left_ring_proximal": "Bip001LFinger3",
    "left_ring_intermediate": "Bip001LFinger31",
    "left_ring_distal": "Bip001LFinger32",
    "left_little_proximal": "Bip001LFinger4",
    "left_little_intermediate": "Bip001LFinger41",
    "left_little_distal": "Bip001LFinger42",
    # fingers (R)
    "right_thumb_metacarpal": "Bip001RFinger0",
    "right_thumb_proximal": "Bip001RFinger01",
    "right_thumb_distal": "Bip001RFinger02",
    "right_index_proximal": "Bip001RFinger1",
    "right_index_intermediate": "Bip001RFinger11",
    "right_index_distal": "Bip001RFinger12",
    "right_middle_proximal": "Bip001RFinger2",
    "right_middle_intermediate": "Bip001RFinger21",
    "right_middle_distal": "Bip001RFinger22",
    "right_ring_proximal": "Bip001RFinger3",
    "right_ring_intermediate": "Bip001RFinger31",
    "right_ring_distal": "Bip001RFinger32",
    "right_little_proximal": "Bip001RFinger4",
    "right_little_intermediate": "Bip001RFinger41",
    "right_little_distal": "Bip001RFinger42",
}

# Spring-bone chain bones (by name prefix family) — physics bones (hair/skirt/ribbons/chest).
SPRING_PREFIXES = ("Bone_Hair", "Bone_Skirt", "Bone_Piao", "Bone_Chest", "Bone_Other")

# ───────────────────── addon enable ─────────────────────
def enable_addons():
    import addon_utils
    for mod in ("bl_ext.user_default.io_scene_ueformat", "bl_ext.blender_org.vrm"):
        try:
            addon_utils.enable(mod, default_set=True, persistent=True)
            log("enabled", mod)
        except Exception as e:
            log("enable FAILED", mod, repr(e))
    ok_ue = hasattr(bpy.ops, "uf") and hasattr(bpy.ops.uf, "import_uemodel")
    if not ok_ue:
        import importlib
        m = importlib.import_module("bl_ext.user_default.io_scene_ueformat")
        if hasattr(m, "register"):
            try: m.register()
            except Exception: pass
    ok_vrm = hasattr(bpy.ops, "export_scene") and hasattr(bpy.ops.export_scene, "vrm")
    return (hasattr(bpy.ops.uf, "import_uemodel"), ok_vrm)


def clean_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


# ───────────────────── import .uemodel (with morphs) ─────────────────────
def import_model():
    from bl_ext.user_default.io_scene_ueformat.importer.logic import UEFormatImport
    from bl_ext.user_default.io_scene_ueformat.options import UEModelOptions
    opts = UEModelOptions(
        link=True,
        scale_factor=0.01,           # UE cm -> m
        import_morph_targets=True,   # KEEP morphs: 155 facial shapes -> VRM expressions
        import_collision=False,
        import_sockets=False,
        import_virtual_bones=False,
        reorient_bones=False,
    )
    before = set(bpy.data.objects)
    UEFormatImport(opts).import_file(str(UEMODEL))
    new = [o for o in set(bpy.data.objects) - before]
    arm = next((o for o in new if o.type == "ARMATURE"), None)
    meshes = [o for o in new if o.type == "MESH"]
    if arm is None:
        for o in meshes:
            if o.parent and o.parent.type == "ARMATURE":
                arm = o.parent
                break
    log("imported:", len(meshes), "mesh, armature=", arm.name if arm else None)
    total_sk = 0
    for m in meshes:
        if m.data.shape_keys:
            total_sk += len(m.data.shape_keys.key_blocks) - 1  # minus Basis
    log("shape keys (morphs) total:", total_sk)
    return arm, meshes


# ───────────────────── bind textures (diffuse + normal) ─────────────────────
def find_tex(mat_name, suffix):
    """material MI_R2T1...Bangs01 -> T_R2T1...Bangs01<suffix>.png (lenient)."""
    core = mat_name[3:] if mat_name.startswith("MI_") else mat_name
    exact = MODEL_DIR / ("T_" + core + suffix + ".png")
    if exact.exists():
        return exact
    pngs = sorted(MODEL_DIR.glob("*.png"))
    cands = [p for p in pngs if core in p.stem and p.stem.endswith(suffix)]
    if cands:
        return cands[0]
    core2 = core.rstrip("0123456789")
    cands = [p for p in pngs if core2 in p.stem and p.stem.endswith(suffix)]
    return cands[0] if cands else None


def bind_textures(meshes):
    bound = 0
    seen = set()
    for ob in meshes:
        for slot in ob.material_slots:
            mat = slot.material
            if mat is None or mat.name in seen:
                continue
            seen.add(mat.name)
            dpng = find_tex(mat.name, DIFFUSE_SUFFIX)
            if dpng is None:
                log("  no diffuse for", mat.name)
                continue
            mat.use_nodes = True
            nt = mat.node_tree
            nt.nodes.clear()
            out = nt.nodes.new("ShaderNodeOutputMaterial"); out.location = (400, 0)
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled"); bsdf.location = (0, 0)
            tex = nt.nodes.new("ShaderNodeTexImage"); tex.location = (-500, 100)
            try:
                tex.image = bpy.data.images.load(str(dpng), check_existing=True)
            except Exception as e:
                log("  diffuse load fail", dpng.name, repr(e)); continue
            bsdf.inputs["Roughness"].default_value = 0.6
            if "Specular IOR Level" in bsdf.inputs:
                bsdf.inputs["Specular IOR Level"].default_value = 0.2
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
            # normal map if present (_N)
            npng = find_tex(mat.name, "_N")
            if npng is not None:
                ntex = nt.nodes.new("ShaderNodeTexImage"); ntex.location = (-500, -250)
                nmap = nt.nodes.new("ShaderNodeNormalMap"); nmap.location = (-180, -250)
                try:
                    nimg = bpy.data.images.load(str(npng), check_existing=True)
                    nimg.colorspace_settings.name = "Non-Color"
                    ntex.image = nimg
                    nt.links.new(ntex.outputs["Color"], nmap.inputs["Color"])
                    nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])
                except Exception as e:
                    log("  normal load fail", npng.name, repr(e))
            # IMPORTANT: do NOT wire _D alpha -> opacity (game alpha = packed mask). Opaque.
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
            mat.blend_method = "OPAQUE"
            if hasattr(mat, "use_backface_culling"):
                mat.use_backface_culling = False
            bound += 1
            log("  bound", mat.name, "->", dpng.name, "+N" if npng else "")
    log("materials bound:", bound)


# ───────────────────── VRM humanoid assignment ─────────────────────
def setup_humanoid(arm):
    """Set spec_version=1.0 and assign each VRM humanoid bone to its Bip001 bone."""
    from bl_ext.blender_org.vrm.editor.extension_accessor import get_armature_extension
    bone_names = set(arm.data.bones.keys())
    ext = get_armature_extension(arm.data)
    try:
        ext.spec_version = ext.SPEC_VERSION_VRM1
    except Exception as e:
        log("spec_version set warn:", repr(e))
    hb = ext.vrm1.humanoid.human_bones
    assigned = 0
    missing = []
    for attr, bip in HUMANOID_MAP.items():
        if bip not in bone_names:
            missing.append((attr, bip + " [no bone]")); continue
        node = getattr(hb, attr, None)
        if node is None:
            missing.append((attr, bip + " [no vrm slot]")); continue
        node.node.bone_name = bip
        assigned += 1
    log("humanoid assigned:", assigned, "/", len(HUMANOID_MAP))
    if missing:
        log("  UNMAPPED:", ", ".join(f"{v}->{b}" for v, b in missing))
    # rest pose as the canonical pose
    try:
        ext.vrm1.humanoid.pose = ext.vrm1.humanoid.POSE_REST_POSITION_POSE.identifier
    except Exception:
        pass
    return assigned


# ───────────────────── spring bones (hair/skirt/piao/chest) ─────────────────────
def _chain_from(arm, root_name, spring):
    """Walk root->single-child descendants, adding a joint per bone (incl. a tail joint)."""
    bones = arm.data.bones
    cur = bones.get(root_name)
    chain = []
    guard = 0
    while cur is not None and guard < 64:
        chain.append(cur.name)
        kids = [c for c in cur.children if c.name.startswith(SPRING_PREFIXES)]
        cur = kids[0] if len(kids) == 1 else (kids[0] if kids else None)
        guard += 1
        if cur and cur.name in chain:
            break
    # add joints
    for i, bname in enumerate(chain):
        j = spring.add_joint()
        j.node.bone_name = bname
        j.hit_radius = 0.02
        j.stiffness = 1.2 if i == 0 else 0.7      # root stiffer, tips looser
        j.drag_force = 0.6
        j.gravity_power = 0.15
        j.gravity_dir = (0.0, -1.0, 0.0)
    return chain


def setup_spring_bones(arm):
    from bl_ext.blender_org.vrm.editor.extension_accessor import get_armature_extension
    ext = get_armature_extension(arm.data)
    sb = ext.spring_bone1
    bones = arm.data.bones
    # spring-chain roots = spring-prefixed bones whose PARENT is NOT spring-prefixed
    roots = [b.name for b in bones
             if b.name.startswith(SPRING_PREFIXES)
             and not (b.parent and b.parent.name.startswith(SPRING_PREFIXES))]
    log("spring chain roots:", len(roots))
    made = 0
    for r in roots:
        spring = sb.add_spring()
        spring.vrm_name = r
        chain = _chain_from(arm, r, spring)
        if len(chain) >= 2:
            made += 1
        else:
            # 1-bone chain still valid but trivial; keep it
            made += 1
    log("springs created:", made)
    return made


# ───────────────────── expressions (morph -> VRM presets) ─────────────────────
# VRM preset slot : list of (morph/shape-key name, weight). Morphs come from the 155
# facial shape keys parsed from the uemodel. Missing morphs are skipped gracefully.
EXPRESSION_BINDS = {
    "blink":     [("E_Close", 1.0), ("E_Close_R", 1.0), ("E_Close_L", 1.0)],
    "blink_left":  [("E_Close_L", 1.0)],
    "blink_right": [("E_Close_R", 1.0)],
    # visemes
    "aa": [("M_A", 1.0)],
    "oh": [("M_O", 1.0)],
    "ou": [("M_O", 0.6), ("M_pout_Up", 0.5), ("M_pout_Down", 0.5)],
    "ee": [("M_Smile_R", 0.5), ("M_Smile_L", 0.5), ("M_OpenSmall", 0.6)],
    "ih": [("M_OpenSmall", 0.7), ("M_Trapezoid", 0.4)],
    # emotions
    "happy":     [("M_Smile_R", 1.0), ("M_Smile_L", 1.0), ("E_Smile_R", 1.0), ("E_Smile_L", 1.0),
                  ("B_Happy", 0.8), ("B_Cheerful", 0.6)],
    "angry":     [("M_Anger", 1.0), ("E_Anger_R", 1.0), ("E_Anger_L", 1.0),
                  ("B_Anger_R", 1.0), ("B_Anger_L", 1.0)],
    "sad":       [("E_Sad_R", 1.0), ("E_Sad_L", 1.0), ("B_Sad_R", 1.0), ("B_Sad_L", 1.0),
                  ("M_Ennui_R", 0.6), ("M_Ennui_L", 0.6)],
    "relaxed":   [("E_Smile_R", 0.6), ("E_Smile_L", 0.6), ("B_Flat", 0.5), ("M_Smile_R", 0.3),
                  ("M_Smile_L", 0.3)],
    "surprised": [("M_O", 0.8), ("E_Stare_R", 0.8), ("E_Stare_L", 0.8), ("B_Up_Add_R", 0.8),
                  ("B_Up_Add_L", 0.8)],
    "neutral":   [],
}


def _shapekey_mesh_index(meshes):
    """Map shape-key name -> (mesh_object_name, key_name) for the first mesh that has it."""
    idx = {}
    for ob in meshes:
        sk = ob.data.shape_keys
        if not sk:
            continue
        for kb in sk.key_blocks:
            if kb.name == "Basis":
                continue
            idx.setdefault(kb.name, (ob.name, kb.name))
    return idx


def setup_expressions(arm, meshes):
    from bl_ext.blender_org.vrm.editor.extension_accessor import get_armature_extension
    ext = get_armature_extension(arm.data)
    preset = ext.vrm1.expressions.preset
    sk_index = _shapekey_mesh_index(meshes)
    log("distinct shape-key names available:", len(sk_index))
    made = 0
    for slot, binds in EXPRESSION_BINDS.items():
        expr = getattr(preset, slot, None)
        if expr is None:
            log("  no preset slot:", slot); continue
        n = 0
        for morph_name, w in binds:
            hit = sk_index.get(morph_name)
            if hit is None:
                continue
            mesh_obj_name, key_name = hit
            b = expr.morph_target_binds.add()
            b.node.mesh_object_name = mesh_obj_name
            b.index = key_name
            b.weight = float(w)
            n += 1
        if n:
            made += 1
        log(f"  expr {slot}: {n}/{len(binds)} binds")
    log("expression presets populated:", made)
    return made


# ───────────────────── size optimization ─────────────────────
def _used_morph_names():
    used = set()
    for binds in EXPRESSION_BINDS.values():
        for name, _w in binds:
            used.add(name)
    return used


def prune_morphs(meshes):
    """Delete shape keys not referenced by any expression. glTF morph deltas dominate size."""
    keep = _used_morph_names()
    removed = 0
    for ob in meshes:
        sk = ob.data.shape_keys
        if not sk:
            continue
        # collect removable names first (don't mutate while iterating)
        names = [kb.name for kb in sk.key_blocks if kb.name != "Basis" and kb.name not in keep]
        for nm in names:
            kb = ob.data.shape_keys.key_blocks.get(nm)
            if kb is None:
                continue
            ob.shape_key_remove(kb)
            removed += 1
    log("pruned morphs:", removed, "(kept", len(keep), "referenced)")


def resize_textures():
    for img in list(bpy.data.images):
        if not img or img.size[0] == 0:
            continue
        w, h = img.size[0], img.size[1]
        cap = MAX_TEX
        for key, v in TEX_MAX_OVERRIDE.items():
            if key in img.name:
                cap = v; break
        big = max(w, h)
        if big <= cap:
            continue
        s = cap / float(big)
        nw, nh = max(1, int(w * s)), max(1, int(h * s))
        try:
            img.scale(nw, nh)
            log(f"  resized {img.name}: {w}x{h} -> {nw}x{nh}")
        except Exception as e:
            log("  resize fail", img.name, repr(e))


def decimate(meshes, target_tris=30000):
    """Collapse-decimate. With shape keys present Blender blocks modifier_apply, so we
    decimate via the modifier only if there are NO shape keys; otherwise skip (morphs kept
    for expressions take priority over poly count at desktop-pet scale)."""
    def total():
        n = 0
        for ob in meshes:
            ob.data.calc_loop_triangles(); n += len(ob.data.loop_triangles)
        return n
    cur = total()
    log("tris:", cur)
    has_sk = any(ob.data.shape_keys for ob in meshes)
    if has_sk:
        log("  shape keys present -> skip decimate (preserve morphs)")
        return
    if cur <= target_tris:
        return
    ratio = max(0.05, min(1.0, target_tris / float(cur)))
    for ob in meshes:
        m = ob.modifiers.new("MF_Dec", "DECIMATE"); m.ratio = ratio
        bpy.context.view_layer.objects.active = ob
        try: bpy.ops.object.modifier_apply(modifier=m.name)
        except Exception as e: log("  decimate fail", ob.name, repr(e))
    log("tris after:", total())


# __APPEND_MARKER__
def set_meta(arm):
    from bl_ext.blender_org.vrm.editor.extension_accessor import get_armature_extension
    ext = get_armature_extension(arm.data)
    try:
        meta = ext.vrm1.meta
        meta.vrm_name = "Feixue"
        meta.version = "1.0"
        if hasattr(meta, "authors"):
            try:
                a = meta.authors.add(); a.value = "KURO GAMES (assets) / personal use"
            except Exception:
                pass
        # license: avatar use permissions vary by addon version; leave defaults if unknown
        log("meta set: Feixue")
    except Exception as e:
        log("meta warn:", repr(e))


def export_vrm(arm):
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    # EXEC_DEFAULT skips invoke() dialogs; ignore_warning passes through non-fatal warnings.
    res = bpy.ops.export_scene.vrm(
        "EXEC_DEFAULT",
        filepath=str(OUT_VRM),
        armature_object_name=arm.name,
        ignore_warning=True,
    )
    log("export result:", res)
    if OUT_VRM.exists():
        log("EXPORTED", OUT_VRM, round(OUT_VRM.stat().st_size / 1048576.0, 1), "MB")
        return True
    log("EXPORT FAILED — file not written (likely validation errors above)")
    return False


# ───────────────────── main ─────────────────────
def main():
    log("=== feixue -> VRM start ===")
    if not UEMODEL.exists():
        log("FATAL: uemodel not found:", UEMODEL); sys.exit(2)
    clean_scene()
    ue_ok, vrm_ok = enable_addons()
    if not ue_ok:
        log("FATAL: UEFormat not available"); sys.exit(3)
    if not vrm_ok:
        log("FATAL: VRM addon not available"); sys.exit(3)

    arm, meshes = import_model()
    if arm is None or not meshes:
        log("FATAL: import produced no armature/mesh"); sys.exit(4)

    bind_textures(meshes)
    n_h = setup_humanoid(arm)
    if n_h < 15:
        log("WARN: few humanoid bones assigned; VRM validation may cancel export")
    setup_spring_bones(arm)
    setup_expressions(arm, meshes)
    # size optimization (before export): prune unused morphs, shrink textures, decimate
    prune_morphs(meshes)
    resize_textures()
    decimate(meshes)
    set_meta(arm)
    ok = export_vrm(arm)
    log("=== feixue -> VRM done ===" if ok else "=== feixue -> VRM FAILED ===")
    if not ok:
        sys.exit(5)


if __name__ == "__main__":
    main()
# __APPEND_MARKER__
