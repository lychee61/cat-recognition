"""
自动计算宠物图的身体热区坐标

背景：图片经过重新处理后（去水印 + 收紧抠图），
      尺寸比例和主体位置都变了，手写的热区坐标会失准。

做法：检测不透明像素的分布，按上下三分之一定位头/背/肚。
      头部 = 顶部最宽的一段（猫头通常比身体窄但集中），
      实践中用「上部 45% 区域内的不透明像素重心」定头，
      「下部 45%」定背，最底部定肚。
输出：可直接粘进 index.html 的 HS_MAP 格式。
"""
import json
import os
import numpy as np
from PIL import Image

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cat-site", "assets", "pet")


def analyze(name):
    im = Image.open(os.path.join(ASSETS, name)).convert("RGBA")
    w, h = im.size
    a = np.asarray(im)
    alpha = a[:, :, 3]
    ys, xs = np.nonzero(alpha > 40)
    if len(xs) == 0:
        return None

    x0, x1 = xs.min() / w, xs.max() / w
    y0, y1 = ys.min() / h, ys.max() / h

    # 按高度分成 10 段，统计每段的不透明像素数
    rows = (alpha > 40).sum(axis=1)
    seg = []
    for i in range(10):
        s = int(rows[int(h * i / 10):int(h * (i + 1) / 10)].sum())
        seg.append(s)

    # 找上半部（0-45%）的重心作为头
    head_rows = slice(0, int(h * 0.45))
    # 找上半部（0-45%）最"密"的水平带 —— 猫头通常集中在那里
    head_mask = alpha[head_rows] > 40
    col_density = head_mask.sum(axis=0)
    if col_density.sum() > 0:
        # 用加权重心，但对"稀疏但集中的头部"更敏感：取密度前 30% 的列
        thr = np.percentile(col_density[col_density > 0], 70)
        strong = np.where(col_density >= thr)[0]
        head_cx = strong.mean() / w
    else:
        head_cx = (x0 + x1) / 2
    hy, hx = np.nonzero(head_mask)
    head_cy = hy.mean() / h if len(hy) else y0 + (y1 - y0) * 0.25

    # 背：中段 45-75%
    mid_mask = alpha[int(h * 0.45):int(h * 0.75)] > 40
    my, mx = np.nonzero(mid_mask)
    if len(mx):
        back_cx = mx.mean() / w
        back_cy = (my.mean() + h * 0.45) / h
    else:
        back_cx, back_cy = head_cx, head_cy + 0.15

    # 肚：最下面一段有像素的部分
    belly_mask = alpha[int(h * 0.72):] > 40
    by, bx = np.nonzero(belly_mask)
    if len(bx):
        belly_cx = bx.mean() / w
        belly_cy = (by.mean() + h * 0.72) / h
    else:
        belly_cx, belly_cy = back_cx, back_cy + 0.1

    def box(cx, cy, rw, rh):
        return {
            "x": max(0, int((cx - rw) * 100)),
            "y": max(0, int((cy - rh) * 100)),
            "w": int(rw * 200),
            "h": int(rh * 200),
        }

    return {
        "size": [w, h],
        "content": [round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3)],
        "seg": seg,
        "head": box(head_cx, head_cy, 0.17, 0.16),
        "back": box(back_cx, back_cy, 0.19, 0.14),
        "belly": box(belly_cx, belly_cy, 0.17, 0.13),
    }


if __name__ == "__main__":
    out = {}
    for name in ["pet_idle.png", "pet_happy.png", "pet_nuzzle.png"]:
        r = analyze(name)
        out[name] = r
        print(f"\n{name}  {r['size']}  内容范围 {r['content']}")
        print("  头:", r["head"], " 背:", r["back"], " 肚:", r["belly"])
        mx = max(r["seg"]) or 1
        for i, v in enumerate(r["seg"]):
            print(f"   {i*10:>3}-{i*10+10:>3}%: {v:>7} {'#' * int(v / mx * 40)}")

    # 输出可直接用的 HS_MAP
    print("\n=== HS_MAP（可直接粘进 index.html）===")
    print("  const HS_MAP = {")
    for name, r in out.items():
        h, b, e = r["head"], r["back"], r["belly"]
        print(f"    '{name}': {{ hsHead: [{h['x']},{h['y']},{h['w']},{h['h']}], "
              f"hsBack: [{b['x']},{b['y']},{b['w']},{b['h']}], "
              f"hsBelly: [{e['x']},{e['y']},{e['w']},{e['h']}] }},")
    print("  };")

    with open(os.path.join(ASSETS, "hotspots.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print("\n已写入 assets/pet/hotspots.json")
