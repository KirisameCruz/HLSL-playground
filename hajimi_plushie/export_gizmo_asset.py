from __future__ import annotations

import base64
import io
import json
from pathlib import Path
import numpy as np
from PIL import Image
from ysm_engine.renderer import BedrockScene


OUT_DIR = Path(__file__).resolve().parent / "out"


def build_gizmo_bundle() -> Path:
    geo_path = OUT_DIR / "main.json"
    tex_path = OUT_DIR / "default.png"

    # Crop atlas tightly to used height (rounded up to multiple of 8) to keep base64 tiny!
    img = Image.open(tex_path).convert("RGBA")
    arr = np.asarray(img)
    ys = np.where(arr[:, :, 3] > 0)[0]
    used_h = int(ys.max()) + 2 if len(ys) else img.height
    crop_h = min(img.height, ((used_h + 7) // 8) * 8)
    crop_w = img.width
    cropped = img.crop((0, 0, crop_w, crop_h))
    buf = io.BytesIO()
    cropped.save(buf, format="PNG", optimize=True)
    png_b64 = base64.b64encode(buf.getvalue()).decode("ascii")

    # Use ysm-ai-engine's exact BedrockScene right-handed triangle baker!
    scene = BedrockScene(geo_path, tex_path)
    verts, uvs, normals = scene.build_triangles()  # (N,3,3), (N,3,2) in pixel coords, (N,3)

    # Rotate 180 deg around Y: (x, y, z) -> (-x, y, -z)
    # Pure rigid right-handed rotation! Moves face from -Z to +Z (facing default yaw=0 camera at +Z)
    # while keeping Viewer-Left = Pink eye (-X) and Viewer-Right = Gold eye (+X)!
    verts_rot = verts.copy()
    verts_rot[:, :, 0] = -verts[:, :, 0]
    verts_rot[:, :, 2] = -verts[:, :, 2]
    normals_rot = normals.copy()
    normals_rot[:, 0] = -normals[:, 0]
    normals_rot[:, 2] = -normals[:, 2]

    flat_pts = verts_rot.reshape(-1, 3)
    mn = flat_pts.min(axis=0)
    mx = flat_pts.max(axis=0)
    center = (mn + mx) * 0.5
    scale = 1.92 / float(max(mx - mn))

    pos_q = np.round((verts_rot - center) * scale * 1000.0).astype("<i2")  # (N, 3, 3)
    # Repeat per-triangle normal for each of its 3 vertices
    nrm_q = np.round(np.repeat(normals_rot[:, None, :], 3, axis=1) * 100.0).astype("<i1")  # (N, 3, 3)

    # Remap pixel UVs to cropped atlas [0, 1] -> quantized Int16 [0..10000]
    uv_norm = np.empty_like(uvs, dtype=np.float64)
    uv_norm[:, :, 0] = uvs[:, :, 0] / float(crop_w)
    uv_norm[:, :, 1] = uvs[:, :, 1] / float(crop_h)
    uv_q = np.round(uv_norm * 10000.0).astype("<i2")

    n_verts = int(verts_rot.shape[0] * 3)
    bundle = {
        "verts": n_verts,
        "tex": f"data:image/png;base64,{png_b64}",
        "pos": base64.b64encode(pos_q.tobytes()).decode("ascii"),
        "nrm": base64.b64encode(nrm_q.tobytes()).decode("ascii"),
        "uv": base64.b64encode(uv_q.tobytes()).decode("ascii"),
    }
    out_json = OUT_DIR / "hajimi_gizmo_bundle.json"
    out_json.write_text(json.dumps(bundle, separators=(",", ":")), encoding="utf-8")
    print(
        f"Baked {n_verts} verts ({n_verts//3} tris), "
        f"cropped tex {crop_w}x{crop_h} ({len(png_b64)} b64 chars), "
        f"total bundle = {out_json.stat().st_size} bytes -> {out_json}"
    )
    return out_json


if __name__ == "__main__":
    build_gizmo_bundle()
