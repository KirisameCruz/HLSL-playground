from __future__ import annotations

from pathlib import Path
import numpy as np
from ysm_engine.builder import YSMModel, parse_color
from ysm_engine.export_bbmodel import export_bbmodel


OUT_DIR = Path(__file__).resolve().parent / "out"

# Unified 16x Minecraft voxel unit: 1 pixel = 0.625 Bedrock units (16px = 10.0u head width!)
PX = 0.625

# Discrete 16x hand-crafted pixel-art palette (crisp stepped tiers, zero blurry smooth gradients!)
PAL = {
    "h_hi": "#C8E0FF",      # Crown specular highlight
    "h_top": "#9EC4FF",     # Sky periwinkle top
    "h_up": "#90A9FC",      # Upper blue-lavender
    "h_mid": "#8D7FF4",     # Signature lavender
    "h_low": "#B483F7",     # Lower violet-pink
    "h_tip": "#E78AF8",     # Pastel pink-magenta tips
    "h_sh": "#6E5FD6",      # Deep lavender shadow (under-bangs / parting / intake pocket)
    "h_dark": "#5647B8",    # Deepest crease / ear rim
    "skin": "#FFE5D4",
    "skin_sh": "#F1C6B4",
    "blush": "#F7A2B6",
    "mouth": "#9A4E5E",
    "lash": "#3A1E3D",
    "white": "#FFFFFF",
    "sclera_sh": "#E3DCEF",
    "pink_dk": "#961452",
    "pink_md": "#DF2F85",
    "pink_lt": "#FF7CC4",
    "gold_dk": "#9E6008",
    "gold_md": "#E29B18",
    "gold_lt": "#FFE45E",
    "ear_in": "#F6B5CB",
    "ear_lt": "#FCE0EA",
    "star_w": "#FFFFFF",
    "star_c": "#A992FA",
    "star_g": "#FFEFA8",
    "navy": "#231F44",
    "navy_hi": "#39326E",
    "ribbon": "#7F54D9",
    "ribbon_hi": "#C3A8FF",
    "lace": "#E4DDFF",
    "boot": "#2A1F4D",
    "boot_hi": "#48377E",
    "sole": "#8F7DF2",
}


def c(key: str) -> tuple[int, int, int, int]:
    return parse_color(PAL[key])


def hair_band(norm_y: float, shade_offset: int = 0) -> tuple[int, int, int, int]:
    """Discrete 5-tier 16x pixel hair color from top (0.0) to tips (1.0)."""
    tiers = ["h_top", "h_up", "h_mid", "h_low", "h_tip"]
    if norm_y < 0.22:
        idx = 0
    elif norm_y < 0.44:
        idx = 1
    elif norm_y < 0.66:
        idx = 2
    elif norm_y < 0.84:
        idx = 3
    else:
        idx = 4
    if shade_offset < 0:
        return c("h_sh") if idx <= 2 else c("h_mid")
    if shade_offset > 0:
        idx = max(0, idx - 1)
    return c(tiers[idx])


def make_16x_hair_patch(
    w: int,
    h: int,
    y_top_world: float,
    y_bot_world: float,
    highlight_y: float = -1.0,
    darker: bool = False,
    seed: int = 0,
) -> np.ndarray:
    """Authentic chunky 16x Minecraft pixel hair patch with discrete stepped dithering (no stripes, no smooth blur)."""
    arr = np.empty((h, w, 4), dtype=np.uint8)
    for y in range(h):
        wy = y_top_world - (y_top_world - y_bot_world) * ((y + 0.5) / max(1, h))
        ny = max(0.0, min(1.0, (14.4 - wy) / 10.6))
        for x in range(w):
            # Subtle classic Minecraft 16x checkerboard pixel cluster dither near tier boundaries
            dither = 0.026 if ((x + y + seed) % 2 == 0) else -0.026
            # Slight organic 2px pixel variation (not vertical stripes!)
            cluster = 0.022 if (((x // 2) + (y // 2) + seed) % 3 == 0) else 0.0
            col = hair_band(ny + dither + cluster, shade_offset=-1 if darker else 0)
            # Chunky 16x anime halo highlight pixels around highlight_y
            if not darker and highlight_y > 0 and abs(wy - highlight_y) < 0.45:
                if (x + seed) % 4 in (1, 2):
                    col = c("h_hi")
            arr[y, x] = col
    return arr


def paint_16x_face(face: str, w: int, h: int) -> np.ndarray:
    """Strict 16x15 Minecraft pixel face matching ref #2: chunky heterochromia eyes, blush, :3 mouth, clean gap for center bang!"""
    if face == "north":
        arr = np.empty((h, w, 4), dtype=np.uint8)
        arr[:, :] = c("skin")

        # Top forehead shadow under bangs (top 4 pixel rows)
        for y in range(min(3, h)):
            arr[y, :] = c("h_up")
        if h > 3:
            arr[3, :] = c("h_sh")
        if h > 4:
            arr[4, :] = c("skin_sh")

        # Chin bottom soft shadow row
        arr[h - 1, :] = c("skin_sh")

        # Exact 16x pixel coordinates (designed for w=16, h=15)
        # Left eye (Viewer's left = -X = PINK): x in [2..5], y in [6..10]
        # Right eye (Viewer's right = +X = GOLD): x in [10..13], y in [6..10]
        # Leaves a crisp 4-pixel center bridge [6..9] right below the center eye-bang!
        if w >= 16 and h >= 15:
            # Upper eyelashes (1px chunky dark purple-brown)
            arr[6, 2:6] = c("lash")
            arr[6, 10:14] = c("lash")
            # Sclera background
            arr[7:11, 2:6] = c("white")
            arr[7:11, 10:14] = c("white")
            arr[7, 2] = c("sclera_sh")
            arr[7, 13] = c("sclera_sh")

            # PINK eye (left side of face, columns 3..5)
            arr[7:11, 3:6] = c("pink_md")
            arr[7:9, 3:5] = c("pink_dk")
            arr[10, 3:6] = c("pink_lt")
            arr[7, 3] = c("white")      # Big 1px crisp top-left highlight
            arr[9, 5] = c("ear_lt")     # Tiny bottom-right sparkle

            # GOLD eye (right side of face, columns 10..12)
            arr[7:11, 10:13] = c("gold_md")
            arr[7:9, 11:13] = c("gold_dk")
            arr[10, 10:13] = c("gold_lt")
            arr[7, 10] = c("white")     # Big 1px crisp top-left highlight
            arr[9, 12] = c("star_g")    # Tiny bottom-right sparkle

            # Soft 2x1 blush cheeks under outer eye corners
            arr[11, 1:3] = c("blush")
            arr[11, 13:15] = c("blush")

            # Classic chunky 16x ":3" cat mouth centered at x=6..10, y=12..13
            arr[12, 6] = c("mouth")
            arr[13, 7] = c("mouth")
            arr[12, 8] = c("mouth")
            arr[13, 9] = c("mouth")
            arr[12, 10] = c("mouth")
        return arr

    if face == "up":
        arr = np.empty((h, w, 4), dtype=np.uint8)
        for y in range(h):
            for x in range(w):
                dither = 0.05 if ((x + y) % 2 == 0) else -0.05
                arr[y, x] = hair_band(0.14 + dither)
        # Clean center crown hair parting line
        cx = w // 2
        arr[2:h - 2, cx - 1:cx + 1] = c("h_sh")
        return arr

    if face == "down":
        arr = np.empty((h, w, 4), dtype=np.uint8)
        arr[:, :] = c("skin_sh")
        arr[h - 3:h, :] = c("h_low")
        arr[:, 0:2] = c("h_low")
        arr[:, w - 2:w] = c("h_low")
        return arr

    return make_16x_hair_patch(w, h, 13.8, 4.4, highlight_y=11.6, seed=2 if face == "south" else 1)


def paint_16x_torso(face: str, w: int, h: int) -> np.ndarray:
    arr = np.empty((h, w, 4), dtype=np.uint8)
    arr[:, :] = c("navy")
    if face == "north":
        cx = w // 2
        arr[0:2, max(0, cx - 2):min(w, cx + 2)] = c("skin")
        if h >= 6 and w >= 8:
            arr[1, cx - 2] = c("white")
            arr[1, cx + 1] = c("white")
            arr[2, cx - 2:cx + 2] = c("white")
            arr[2, cx - 1:cx + 1] = c("ribbon_hi")
            arr[3, 1:w - 1] = c("ribbon")
            arr[3, cx - 1:cx + 1] = c("ribbon_hi")
            arr[4, cx - 2:cx + 2] = c("skin")
            arr[h - 2, :] = c("navy_hi")
            arr[h - 1, :] = c("white")
        return arr
    if face == "south":
        cx = w // 2
        arr[0:2, max(0, cx - 2):min(w, cx + 2)] = c("skin")
        if h >= 5:
            arr[3, 1:w - 1] = c("ribbon")
            arr[3, cx - 1:cx + 1] = c("ribbon_hi")
            arr[h - 1, :] = c("white")
        return arr
    if face == "up":
        arr[:, :] = c("skin")
        return arr
    if h >= 4:
        arr[3, :] = c("ribbon")
        arr[h - 1, :] = c("white")
    return arr


def paint_16x_skirt(face: str, w: int, h: int) -> np.ndarray:
    arr = np.empty((h, w, 4), dtype=np.uint8)
    arr[:, :] = c("navy")
    if h >= 3:
        arr[0, :] = c("navy_hi")
        arr[h - 1, :] = c("white")
        for x in range(0, w, 2):
            arr[h - 2, x] = c("lace")
    else:
        arr[h - 1, :] = c("white")
    return arr


def paint_16x_sleeve(face: str, w: int, h: int) -> np.ndarray:
    arr = np.empty((h, w, 4), dtype=np.uint8)
    arr[:, :] = c("navy")
    if face == "up":
        arr[:, :] = c("skin")
        return arr
    if h >= 4:
        arr[0, :] = c("white")
        arr[h - 2, :] = c("ribbon_hi")
        arr[h - 1, :] = c("white")
    return arr


def paint_16x_leg(face: str, w: int, h: int) -> np.ndarray:
    arr = np.empty((h, w, 4), dtype=np.uint8)
    if face == "north":
        arr[:, :] = c("boot")
        if h >= 3 and w >= 3:
            arr[0:h - 1, 0:w] = c("boot")
            arr[1:h - 1, 1:w - 1] = c("boot_hi")
            arr[h - 1, :] = c("sole")
        return arr
    if face == "south":
        arr[:, :] = c("skin")
        return arr
    if face == "down":
        arr[:, :] = c("boot")
        arr[0:max(1, h // 3), :] = c("sole")
        return arr
    if face == "up":
        b_end = max(1, int(round(h * 0.42)))
        s_end = max(b_end + 1, int(round(h * 0.78)))
        arr[0:b_end, :] = c("boot")
        if b_end >= 2 and w >= 3:
            arr[0:b_end - 1, 1:w - 1] = c("boot_hi")
        arr[b_end:s_end, :] = c("white")
        if s_end <= h:
            arr[s_end - 1, :] = c("h_mid")
        if s_end < h:
            arr[s_end:h, :] = c("skin")
        return arr
    b_n = max(1, int(round(w * 0.42)))
    s_n = max(b_n + 1, int(round(w * 0.78)))
    if face == "west":
        arr[:, 0:b_n] = c("boot")
        arr[h - 1, 0:b_n] = c("sole")
        arr[:, b_n:s_n] = c("white")
        arr[:, s_n - 1] = c("h_mid")
        arr[:, s_n:w] = c("skin")
    else:
        arr[:, w - b_n:w] = c("boot")
        arr[h - 1, w - b_n:w] = c("sole")
        arr[:, w - s_n:w - b_n] = c("white")
        arr[:, w - s_n] = c("h_mid")
        arr[:, 0:w - s_n] = c("skin")
    return arr


def paint_16x_ear(level: int):
    def _p(face: str, w: int, h: int) -> np.ndarray:
        arr = np.empty((h, w, 4), dtype=np.uint8)
        arr[:, :] = c("h_mid") if level > 0 else c("h_up")
        if face == "up":
            arr[:, :] = c("h_top")
            return arr
        if face == "south":
            arr[:, :] = c("h_sh")
            return arr
        if face == "north":
            if level == 0 and w >= 4 and h >= 2:
                arr[0:h, 1:w - 1] = c("ear_in")
                arr[h - 1, 1:w - 1] = c("ear_lt")
            elif level == 1 and w >= 3 and h >= 2:
                arr[1:h, 1:w - 1] = c("ear_in")
            elif level == 2 and w >= 2:
                arr[h - 1, 0:w] = c("h_mid")
        return arr
    return _p


def build_hajimi_plushie() -> tuple[Path, Path, Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # STRICT unified 16x pixel density: 1.6 texels per Bedrock unit (10u head = 16x16px, ZERO mixels!)
    m = YSMModel(
        identifier="geometry.hajimi_plushie",
        texture_width=256,
        texture_height=256,
        texels_per_unit=1.6,
        visible_bounds_width=2.0,
        visible_bounds_height=2.0,
        visible_bounds_offset=(0.0, 0.75, 0.0),
        atlas_bleed=1,
    )

    # Bone hierarchy (face looks toward -Z; y=0 is sitting ground)
    m.add_bone("Root", pivot=(0, 0, 0))
    m.add_bone("Body", parent="Root", pivot=(0, 2.2, 0))
    m.add_bone("Skirt", parent="Body", pivot=(0, 1.5, 0))
    m.add_bone("RightArm", parent="Body", pivot=(-2.5, 3.8, 0))
    m.add_bone("LeftArm", parent="Body", pivot=(2.5, 3.8, 0))
    m.add_bone("RightLeg", parent="Body", pivot=(-1.25, 0.95, -1.0))
    m.add_bone("LeftLeg", parent="Body", pivot=(1.25, 0.95, -1.0))
    m.add_bone("Tail", parent="Body", pivot=(0, 1.1, 1.8))

    m.add_bone("Head", parent="Body", pivot=(0, 4.375, 0))
    m.add_bone("HairCrown", parent="Head", pivot=(0, 13.75, 0))
    m.add_bone("AirIntake", parent="Head", pivot=(0, 13.125, -4.6875))
    m.add_bone("CenterBang", parent="Head", pivot=(0, 13.125, -5.0))
    m.add_bone("SideBangs", parent="Head", pivot=(0, 12.5, -4.8))
    m.add_bone("SideLocks", parent="Head", pivot=(0, 10.6, -4.4))
    m.add_bone("EarRight", parent="Head", pivot=(-3.125, 14.375, -0.625))
    m.add_bone("EarLeft", parent="Head", pivot=(3.125, 14.375, -0.625))
    m.add_bone("Ahoge", parent="Head", pivot=(0, 14.375, -0.625))
    m.add_bone("BunRight", parent="Head", pivot=(-5.0, 11.25, 1.25))
    m.add_bone("BunLeft", parent="Head", pivot=(5.0, 11.25, 1.25))
    m.add_bone("HairBack", parent="Head", pivot=(0, 12.5, 4.7))

    # Helper for 16x solid voxel hair blocks (strictly quantized to 16x palette & density!)
    def add_16x_hair(bone: str, origin, size, rot=None, rotation=None, pivot=None, mirror_to: str | None = None, name="hb", darker=False, seed=0, hl_y=11.6):
        r = rotation if rotation is not None else rot
        y_bot = origin[1]
        y_top = origin[1] + size[1]
        painter = lambda f, w, h, _yt=y_top, _yb=y_bot, _dk=darker, _s=seed, _hy=hl_y: (
            make_16x_hair_patch(w, h, _yt, _yb, highlight_y=_hy if f in ("north", "south", "east", "west") else -1.0, darker=_dk, seed=_s)
            if f != "up" else np.full((h, w, 4), c("h_top" if not _dk else "h_sh"), dtype=np.uint8)
        )
        if mirror_to:
            m.add_mirrored_cube(bone, mirror_to, origin=origin, size=size, pivot=pivot, rotation=r, face_painter=painter, name=name)
        else:
            m.add_cube(bone, origin=origin, size=size, pivot=pivot, rotation=r, face_painter=painter, name=name)

    # =========================================================================
    # 1. CHUNKY 16x15x15 CORE HEAD (10.0 x 9.375 x 9.375 -> EXACT 16x15px face!)
    # =========================================================================
    m.add_cube(
        "Head",
        origin=(-5.0, 4.375, -4.6875),
        size=(10.0, 9.375, 9.375),
        name="head_core",
        face_dims_override={"north": (16, 15), "south": (16, 15), "east": (15, 15), "west": (15, 15), "up": (16, 15), "down": (16, 15)},
        face_painter=paint_16x_face,
    )

    # =========================================================================
    # 2. 16x STEPPED DOUBLE-ARCH "AIR-INTAKE" (进气口) CROWN & FOREHEAD VOLUME
    # =========================================================================
    # Left & Right 1px-tall stepped hair-puff domes on crown (recessed center part at x=0 -> rounded M-crown!)
    add_16x_hair("HairCrown", (-4.375, 13.75, -4.375), (3.75, 0.625, 8.75), mirror_to="HairCrown", name="crown_arch_puff", seed=1, hl_y=-1)
    # Soft outer-crown rounded step connecting dome down to side walls (breaks sharp cube corners!)
    add_16x_hair("HairCrown", (-5.3125, 11.875, -4.0625), (0.625, 1.875, 8.125), mirror_to="HairCrown", name="crown_side_wrap", seed=2, hl_y=-1)

    # AIR-INTAKE (进气口) FRONT ARCHES:
    # Left & Right puffy stepped brow arches that meet cleanly at the crown parting and swell forward over the eyes!
    add_16x_hair(
        "AirIntake",
        origin=(-4.55, 12.50, -5.58),
        size=(4.45, 1.25, 1.22),
        pivot=(-2.3, 13.75, -4.6875),
        rotation=(-10, 4, -5),
        mirror_to="AirIntake",
        name="intake_arch_top",
        seed=3,
        hl_y=12.8,
    )
    # Recessed inner shadow wall tucked cleanly under the air-intake arch (no dark vertical stripes on forehead!)
    add_16x_hair(
        "AirIntake",
        origin=(-4.375, 11.15, -4.98),
        size=(8.75, 1.50, 0.36),
        name="intake_shadow_cavity",
        darker=True,
        seed=4,
        hl_y=-1,
    )

    # =========================================================================
    # 3. CLEAR "EYE-CENTER BANG" (眼中刘海) vs "OVER-EYE SIDE BANGS" DISTINCTION!
    # =========================================================================
    # 3a. HERO CENTER "EYE-CENTER BANG" (眼中刘海):
    #     Prominent, proudest forward depth, drops cleanly RIGHT BETWEEN the pink & gold eyes (nose bridge sweet spot!)
    add_16x_hair(
        "CenterBang",
        origin=(-0.9375, 9.85, -5.72),
        size=(1.875, 3.65, 0.72),
        pivot=(0, 13.5, -5.0),
        rotation=(-5, 0, 0),
        name="center_eye_bang_upper",
        seed=10,
        hl_y=12.0,
    )
    add_16x_hair(
        "CenterBang",
        origin=(-0.625, 8.55, -5.78),
        size=(1.25, 1.55, 0.62),
        pivot=(0, 10.1, -5.1),
        rotation=(-3, 0, 0),
        name="center_eye_bang_mid",
        seed=11,
        hl_y=-1,
    )
    add_16x_hair(
        "CenterBang",
        origin=(-0.3125, 7.75, -5.80),
        size=(0.625, 0.90, 0.52),
        pivot=(0, 8.65, -5.2),
        rotation=(-2, 0, 0),
        name="center_eye_bang_tip",
        seed=12,
        hl_y=-1,
    )

    # 3b. INNER OVER-EYE BANGS (眼中刘海两侧的空气眉上撮):
    #     Clearly SHORTER & slightly RECESSED behind center bang, arching neatly ABOVE the eyes so the big
    #     heterochromia eyes shine unobstructed, with a crisp 16x M-arch step separating them from the center bang!
    add_16x_hair(
        "SideBangs",
        origin=(-3.4375, 10.625, -5.45),
        size=(2.1875, 2.50, 0.65),
        pivot=(-2.3, 13.1, -4.8),
        rotation=(-8, 5, 4),
        mirror_to="SideBangs",
        name="over_eye_bang_main",
        seed=14,
        hl_y=11.8,
    )
    # Tiny 1px cute wispy pixel nub grazing the inner-upper eye corner (authentic 16x anime eye-bang accent!)
    add_16x_hair(
        "SideBangs",
        origin=(-2.1875, 9.6875, -5.48),
        size=(0.625, 1.25, 0.55),
        pivot=(-1.8, 10.9, -4.9),
        rotation=(-6, 3, -6),
        mirror_to="SideBangs",
        name="over_eye_bang_wisp",
        seed=15,
        hl_y=-1,
    )

    # 3c. OUTER TEMPLE BANGS (bridging smoothly from air-intake arches into cheek locks)
    add_16x_hair(
        "SideBangs",
        origin=(-4.875, 10.00, -5.40),
        size=(1.625, 3.125, 0.85),
        pivot=(-4.1, 13.1, -4.7),
        rotation=(-5, 10, 5),
        mirror_to="SideBangs",
        name="temple_bang_bridge",
        seed=16,
        hl_y=11.8,
    )

    # Chunky authentic 16x voxel 4-point star clip on character's left forehead (+X, viewer's right, matching ref #2!)
    def add_16x_star(bone: str, cx: float, cy: float, cz: float, axis: str = "z", name: str = "star"):
        s = 0.50
        if axis == "z":
            m.add_cube(bone, (cx - s * 0.5, cy - s * 0.5, cz - 0.24), (s, s, 0.48), solid_color=PAL["star_c"], share_sides=True, name=f"{name}_c")
            m.add_cube(bone, (cx - s * 1.5, cy - s * 0.42, cz - 0.18), (s, s * 0.84, 0.36), solid_color=PAL["star_w"], share_sides=True, name=f"{name}_l")
            m.add_cube(bone, (cx + s * 0.5, cy - s * 0.42, cz - 0.18), (s, s * 0.84, 0.36), solid_color=PAL["star_w"], share_sides=True, name=f"{name}_r")
            m.add_cube(bone, (cx - s * 0.42, cy + s * 0.5, cz - 0.18), (s * 0.84, s, 0.36), solid_color=PAL["star_w"], share_sides=True, name=f"{name}_u")
            m.add_cube(bone, (cx - s * 0.42, cy - s * 1.5, cz - 0.18), (s * 0.84, s, 0.36), solid_color=PAL["star_w"], share_sides=True, name=f"{name}_d")
        else:
            m.add_cube(bone, (cx - 0.24, cy - s * 0.5, cz - s * 0.5), (0.48, s, s), solid_color=PAL["star_c"], share_sides=True, name=f"{name}_c")
            m.add_cube(bone, (cx - 0.18, cy - s * 0.42, cz - s * 1.5), (0.36, s * 0.84, s), solid_color=PAL["star_w"], share_sides=True, name=f"{name}_f")
            m.add_cube(bone, (cx - 0.18, cy - s * 0.42, cz + s * 0.5), (0.36, s * 0.84, s), solid_color=PAL["star_w"], share_sides=True, name=f"{name}_b")
            m.add_cube(bone, (cx - 0.18, cy + s * 0.5, cz - s * 0.42), (0.36, s, s * 0.84), solid_color=PAL["star_w"], share_sides=True, name=f"{name}_u")
            m.add_cube(bone, (cx - 0.18, cy - s * 1.5, cz - s * 0.42), (0.36, s, s * 0.84), solid_color=PAL["star_w"], share_sides=True, name=f"{name}_d")

    add_16x_star("SideBangs", 3.15, 11.85, -5.85, axis="z", name="front_star")

    # =========================================================================
    # 4. CHUNKY 16x STEPPED CHEEK SIDE-LOCKS + CUTE 16x OUTWARD PIXEL FLIP TUFTS
    # =========================================================================
    # Solid stepped 16x cheek locks curving gently inward toward the chin (blunt 1px pink tips!)
    add_16x_hair("SideLocks", (-5.50, 7.50, -5.20), (1.25, 4.375, 1.25), rot=(-2, 6, 3), pivot=(-5.0, 11.8, -4.6), mirror_to="SideLocks", name="sidelock_top", seed=20, hl_y=11.4)
    add_16x_hair("SideLocks", (-5.35, 5.00, -5.25), (1.125, 2.625, 1.00), rot=(-4, 10, -6), pivot=(-4.8, 7.5, -4.7), mirror_to="SideLocks", name="sidelock_mid", seed=21, hl_y=-1)
    add_16x_hair("SideLocks", (-4.95, 3.75, -5.30), (0.875, 1.375, 0.75), rot=(-6, 12, -14), pivot=(-4.6, 5.0, -4.8), mirror_to="SideLocks", name="sidelock_tip", seed=22, hl_y=-1)

    # Playful 16x chunky pixel cheek-wing flips (solid 1px-thick blocks, NOT thin paper needles!)
    add_16x_hair("SideLocks", (-6.25, 6.25, -3.125), (1.25, 0.75, 0.75), rot=(0, 8, -14), pivot=(-5.0, 6.6, -2.8), mirror_to="SideLocks", name="wing_tuft_1", seed=23, hl_y=-1)
    add_16x_hair("SideLocks", (-6.00, 4.85, -2.25), (1.125, 0.75, 0.75), rot=(0, -6, 10), pivot=(-4.9, 5.2, -1.9), mirror_to="SideLocks", name="wing_tuft_2", seed=24, hl_y=-1)

    # =========================================================================
    # 5. CHUNKY 16x VOXEL CAT EARS, QUESTION-MARK AHOGE, TWIN BUNS & WAVY BACK HAIR
    # =========================================================================
    m.add_mirrored_cube("EarRight", "EarLeft", origin=(-4.375, 14.25, -1.25), size=(2.50, 1.25, 1.50), pivot=(-3.125, 14.3, -0.5), rotation=(4, 6, -8), face_painter=paint_16x_ear(0), name="ear_0")
    m.add_mirrored_cube("EarRight", "EarLeft", origin=(-4.125, 15.45, -1.10), size=(1.875, 0.95, 1.25), pivot=(-3.125, 14.3, -0.5), rotation=(4, 6, -8), face_painter=paint_16x_ear(1), name="ear_1")
    m.add_mirrored_cube("EarRight", "EarLeft", origin=(-3.875, 16.35, -0.95), size=(1.00, 0.75, 0.90), pivot=(-3.125, 14.3, -0.5), rotation=(4, 6, -8), face_painter=paint_16x_ear(2), name="ear_2")

    # Classic chunky 16x pixel question-mark ahoge (matching ref #2!)
    m.add_cube("Ahoge", (-0.3125, 13.75, -0.9375), (0.625, 1.5625, 0.625), solid_color=PAL["h_up"], share_sides=True, name="ahoge_1")
    m.add_cube("Ahoge", (-0.3125, 15.3125, -0.9375), (0.625, 0.625, 0.625), solid_color=PAL["h_top"], share_sides=True, name="ahoge_2")
    m.add_cube("Ahoge", (0.3125, 15.9375, -0.9375), (1.25, 0.625, 0.625), solid_color=PAL["h_top"], share_sides=True, name="ahoge_3")
    m.add_cube("Ahoge", (1.25, 15.00, -0.9375), (0.625, 0.9375, 0.625), solid_color=PAL["h_tip"], share_sides=True, name="ahoge_4")

    # Chunky 16x twin side buns + side star clips
    m.add_mirrored_cube("BunRight", "BunLeft", origin=(-6.25, 10.3125, 0.0), size=(1.25, 2.50, 2.50), vgradient=(PAL["h_top"], PAL["h_mid"]), name="bun_core")
    m.add_mirrored_cube("BunRight", "BunLeft", origin=(-6.875, 10.9375, 0.625), size=(0.625, 1.25, 1.25), vgradient=(PAL["h_hi"], PAL["h_up"]), name="bun_cap")
    add_16x_star("BunLeft", 5.20, 11.45, -1.25, axis="x", name="side_star_l")
    add_16x_star("BunRight", -5.20, 11.45, -1.25, axis="x", name="side_star_r")

    # Chunky 16x layered wavy back hair (stepped blunt voxel curls matching ref #2!)
    add_16x_hair("HairBack", (-4.375, 3.75, 4.6875), (8.75, 9.375, 0.9375), rot=(6, 0, 0), pivot=(0, 13.1, 4.7), name="back_hair_main", seed=30, hl_y=11.4)
    add_16x_hair("HairBack", (-2.50, 2.50, 5.15), (5.00, 6.25, 0.75), rot=(9, 0, 0), pivot=(0, 8.8, 5.1), name="back_hair_center_curl", seed=31, hl_y=-1)
    add_16x_hair("HairBack", (-5.25, 2.50, 4.35), (2.75, 8.125, 1.00), rot=(9, -8, 6), pivot=(-3.8, 10.6, 4.7), mirror_to="HairBack", name="back_hair_side_curl", seed=32, hl_y=-1)
    add_16x_hair("HairBack", (-5.00, 1.875, 4.65), (1.50, 1.25, 0.75), rot=(12, -8, 10), pivot=(-4.2, 3.1, 4.9), mirror_to="HairBack", name="back_hair_side_tip", seed=33, hl_y=-1)

    # =========================================================================
    # 6. COMPACT MINI SITTING BODY (Kaleidoscope Cookery 16x cute plushie proportions!)
    # =========================================================================
    m.add_cube(
        "Body",
        origin=(-2.50, 0.625, -1.875),
        size=(5.00, 3.75, 3.75),
        name="torso",
        face_dims_override={"north": (8, 6), "south": (8, 6), "east": (6, 6), "west": (6, 6), "up": (8, 6), "down": (8, 6)},
        face_painter=paint_16x_torso,
    )
    # Flared pleated 16x skirt panels
    m.add_cube("Skirt", (-2.8125, 0.25, -2.3125), (5.625, 1.5625, 0.50), pivot=(0, 1.8, -1.85), rotation=(-18, 0, 0), face_painter=paint_16x_skirt, name="skirt_front")
    m.add_cube("Skirt", (-2.8125, 0.25, 1.8125), (5.625, 1.5625, 0.50), pivot=(0, 1.8, 1.85), rotation=(18, 0, 0), face_painter=paint_16x_skirt, name="skirt_back")
    m.add_mirrored_cube("Skirt", "Skirt", origin=(-3.00, 0.25, -2.1875), size=(0.50, 1.5625, 4.375), pivot=(-2.5, 1.8, 0), rotation=(0, 0, 18), face_painter=paint_16x_skirt, name="skirt_side")

    # Small cute angled 16x arms
    m.add_mirrored_cube(
        "RightArm", "LeftArm",
        origin=(-4.0625, 1.75, -0.9375),
        size=(1.5625, 2.25, 1.5625),
        pivot=(-2.5, 3.85, 0),
        rotation=(-8, 0, 26),
        face_painter=paint_16x_sleeve,
        name="arm_sleeve",
    )
    m.add_mirrored_cube(
        "RightArm", "LeftArm",
        origin=(-3.90, 1.05, -0.75),
        size=(1.25, 0.80, 1.25),
        pivot=(-2.5, 3.85, 0),
        rotation=(-8, 0, 26),
        solid_color=PAL["skin"],
        share_sides=True,
        name="arm_hand",
    )

    # Sitting stubby 16x legs sticking forward (-Z) with white socks & deep purple boots
    m.add_mirrored_cube(
        "RightLeg", "LeftLeg",
        origin=(-2.1875, 0.0, -5.3125),
        size=(1.875, 1.875, 4.375),
        pivot=(-1.25, 0.9375, -0.95),
        rotation=(0, 7, 0),
        face_dims_override={"up": (3, 7), "north": (3, 3), "east": (7, 3), "west": (7, 3), "south": (3, 3), "down": (3, 7)},
        face_painter=paint_16x_leg,
        name="leg",
    )

    # Playful chunky 16x stepped blue-to-pink curling cat tail behind (+Z -> +X)
    m.add_cube("Tail", (-0.75, 0.50, 1.65), (1.50, 1.50, 2.1875), pivot=(0, 1.2, 1.85), rotation=(0, -24, 0), solid_color=PAL["h_top"], share_sides=True, name="tail_1")
    m.add_cube("Tail", (0.50, 0.625, 3.00), (2.75, 1.50, 1.50), pivot=(0.6, 1.3, 3.75), rotation=(0, -14, 0), vgradient=(PAL["h_top"], PAL["h_up"]), share_sides=True, name="tail_2")
    m.add_cube("Tail", (2.85, 0.9375, 2.85), (1.875, 1.75, 1.75), pivot=(3.1, 1.4, 3.75), rotation=(0, 10, -22), vgradient=(PAL["h_mid"], PAL["h_low"]), share_sides=True, name="tail_3")
    m.add_cube("Tail", (3.95, 2.15, 2.70), (1.875, 2.00, 1.875), pivot=(4.3, 2.4, 3.65), rotation=(0, 16, -14), vgradient=(PAL["h_low"], PAL["h_tip"]), share_sides=True, name="tail_4")
    m.add_cube("Tail", (4.25, 3.85, 2.60), (1.75, 1.625, 1.75), pivot=(4.9, 4.2, 3.55), rotation=(0, 18, 6), solid_color=PAL["h_tip"], share_sides=True, name="tail_tip")

    geo_path = OUT_DIR / "main.json"
    tex_path = OUT_DIR / "default.png"
    bb_path = OUT_DIR / "hajimi_plushie.bbmodel"
    m.export_main_json(geo_path)
    m.export_texture(tex_path)
    export_bbmodel(geo_path, tex_path, bb_path, model_name="hajimi_plushie")
    print(f"Built {m._cube_count} cubes (stats={m.stats()}) -> {bb_path}")
    return geo_path, tex_path, bb_path


if __name__ == "__main__":
    build_hajimi_plushie()
