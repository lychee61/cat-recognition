"""
计算各部件在画布上的叠放位置（相对于 pet_full 的百分比坐标），供 CSS 动画使用
用法：python backend/pet_layout.py
产出：cat-site/assets/pet/layout.json
"""
import json
import os
from PIL import Image

PET = "cat-site/assets/pet"
SRC = os.path.join(PET, "_src_clean.png")

# 部件在原图(1024x1024)中的裁切框
BOXES = {
    "ear_left":   (0.255, 0.075, 0.175, 0.150),
    "ear_right":  (0.545, 0.085, 0.180, 0.155),
    "head":       (0.215, 0.095, 0.530, 0.440),
    "body":       (0.235, 0.410, 0.530, 0.510),
    "tail_left":  (0.150, 0.570, 0.215, 0.330),
    "tail_right": (0.615, 0.590, 0.230, 0.330),
}


def main():
    src = Image.open(SRC).convert("RGBA")
    sw, sh = src.size

    # pet_full 的实际内容框
    full = Image.open(os.path.join(PET, "pet_full.png")).convert("RGBA")
    fb = full.getbbox()          # 相对 full 图片的透明边界
    fw, fh = full.size

    # full 相对 src 的偏移（full 是从 src 裁剪出来的）
    # 反推：full 的左上角在 src 中的位置
    # src 中主体边界
    src_bbox = src.getbbox()
    off_x = src_bbox[0]
    off_y = src_bbox[1]

    layout = {}
    for name, (rx, ry, rw, rh) in BOXES.items():
        x0, y0 = rx * sw, ry * sh
        x1, y1 = (rx + rw) * sw, (ry + rh) * sh
        part = Image.open(os.path.join(PET, f"{name}.png")).convert("RGBA")
        pw, ph = part.size
        # 部件在 src 中的实际左上角 = 裁切框左上 + 透明边界的偏移
        part_bbox = part.getbbox()
        real_x = x0 + part_bbox[0]
        real_y = y0 + part_bbox[1]
        # 换算成相对 full 左上角的比例
        rel_x = (real_x - off_x) / fw
        rel_y = (real_y - off_y) / fh
        layout[name] = {
            "x": round(rel_x, 4),
            "y": round(rel_y, 4),
            "w": round(pw / fw, 4),
            "h": round(ph / fh, 4),
            # 变换原点（用于旋转/缩放），默认底部中心
            "ox": round(rel_x + (pw / fw) / 2, 4),
            "oy": round(rel_y + (ph / fh), 4),
        }
        print(f"  {name:<11} pos=({rel_x:.3f},{rel_y:.3f}) size=({pw/fw:.3f},{ph/fh:.3f})")

    # 整只猫的显示尺寸（宽高比）
    layout["_meta"] = {
        "full_w": fw,
        "full_h": fh,
        "ratio": round(fw / fh, 4),
    }
    out = os.path.join(PET, "layout.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(layout, f, ensure_ascii=False, indent=2)
    print(f"\n已保存 {out}")


if __name__ == "__main__":
    main()
