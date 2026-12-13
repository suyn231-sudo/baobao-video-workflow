import argparse, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

W,H = 1920,1080


def render_capsule_subtitle_png(text: str, out_png: Path, avatar_left_x: int, strict_center: bool = True, corner_radius: int = 28, pad_x: int = 30, pad_y: int = 14) -> dict:
    font = ImageFont.truetype(FONT_HEAVY, 70)
    letter_spacing = 1.4

    # 1) 在透明临时画布渲染文字并扫描真实可见墨水包围盒 (ink_l, ink_t, ink_r, ink_b)
    tmp = Image.new("RGBA", (W, 240), (0, 0, 0, 0))
    td = ImageDraw.Draw(tmp)
    cur_x = 120.0
    for ch in text:
        td.text((cur_x, 60), ch, font=font, fill=(255, 255, 255, 255))
        cur_x += font.getlength(ch) + letter_spacing
    if cur_x > W-48:
        raise ValueError("字幕过长，请按语义拆行")
    ink_bbox = tmp.getbbox()
    if not ink_bbox:
        raise ValueError(f"Empty subtitle ink for text: {text!r}")
    ink_im = tmp.crop(ink_bbox)
    ink_w, ink_h = ink_im.size

    # 参考高度确保全片各句胶囊高度稳定统一不上下跳动
    ref_tmp = Image.new("RGBA", (400, 240), (0, 0, 0, 0))
    ImageDraw.Draw(ref_tmp).text((40, 60), "国《》", font=font, fill=(255, 255, 255, 255))
    rb = ref_tmp.getbbox()
    ref_h = (rb[3] - rb[1]) if rb else 72

    box_w = ink_w + 2 * pad_x
    box_h = max(ink_h, ref_h) + 2 * pad_y
    radius = min(corner_radius, box_h // 2)

    box_x0 = int(round((W - box_w) / 2.0))
    if not strict_center:
        safe_right = avatar_left_x - 28
        if box_x0 + box_w > safe_right:
            box_x0 = max(48, safe_right - box_w)
    box_x1 = box_x0 + box_w
    box_y1 = H - 44
    box_y0 = box_y1 - box_h

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    # PIL rounded_rectangle 含右/下端点，-1 确保精确像素宽 box_w、高 box_h
    draw.rounded_rectangle([box_x0, box_y0, box_x1 - 1, box_y1 - 1], radius=radius, fill=(10, 12, 16, 158))
    paste_x = box_x0 + pad_x
    paste_y = box_y0 + (box_h - ink_h) // 2
    canvas.alpha_composite(ink_im, (paste_x, paste_y))
    canvas.save(out_png)

    left_pad_px = paste_x - box_x0
    right_pad_px = (box_x1 - 1) - (paste_x + ink_w - 1)
    return {
        "text": text,
        "box": [box_x0, box_y0, box_x1, box_y1],
        "ink_w": ink_w,
        "ink_h": ink_h,
        "left_pad_px": left_pad_px,
        "right_pad_px": right_pad_px,
        "symmetry_diff_px": abs(left_pad_px - right_pad_px),
        "center_x": round((box_x0 + box_x1) / 2.0, 1),
        "radius": radius,
        "overlaps_avatar": box_x1 > avatar_left_x,
        "gap_to_avatar_px": avatar_left_x - box_x1,
    }



if __name__=="__main__":
    p = argparse.ArgumentParser()
    p.add_argument("font")
    p.add_argument("text")
    p.add_argument("output",type=Path)
    p.add_argument("--avoid-right",type=int,help="角色最左像素")
    a=p.parse_args()
    FONT_HEAVY = a.font
    if a.output.exists():
        p.error("use a new PNG path")
    print(json.dumps(render_capsule_subtitle_png(a.text,a.output,a.avoid_right or W, a.avoid_right is None),ensure_ascii=False))
