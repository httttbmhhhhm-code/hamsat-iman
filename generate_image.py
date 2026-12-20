"""
generate_image.py — قناة أسماء الله الحسنى
يولّد صورة/طبقة نص عربية بتصميم أنيق:
- الاسم بخط كبير ذهبي، والشرح تحته بالأبيض
- خطوط جميلة (Amiri للنص، Aref Ruqaa للعنوان) مع fallback تلقائي
- يعتمد على محرك raqm فـ Pillow للتشكيل العربي الصحيح
- transparent=True يولّد طبقة شفافة لتوضع فوق فيديو خلفية

الخطوط: ضعها فـ assets/fonts/  (أو assets/)
  - Amiri-Bold.ttf  (+ Amiri-Regular.ttf)      ← النص الرئيسي
  - ArefRuqaa-Bold.ttf (أو ArefRuqaa-Regular)  ← العنوان العلوي (اختياري)
  تحميل مجاني من Google Fonts: Amiri / Aref Ruqaa
  إذا لم توجد، يستعمل NotoNaskhArabic-Bold.ttf القديم.
"""
import os
from PIL import Image, ImageDraw, ImageFont

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
FONT_DIRS = [os.path.join(ASSETS_DIR, "fonts"), ASSETS_DIR]

# ترتيب التفضيل: أول خط موجود يُستعمل
NAME_FONT_CANDIDATES = ["Amiri-Bold.ttf", "Amiri-Regular.ttf", "NotoNaskhArabic-Bold.ttf"]
BODY_FONT_CANDIDATES = ["Amiri-Regular.ttf", "Amiri-Bold.ttf", "NotoNaskhArabic-Bold.ttf"]
TITLE_FONT_CANDIDATES = ["ArefRuqaa-Bold.ttf", "ArefRuqaa-Regular.ttf", "Amiri-Bold.ttf",
                         "NotoNaskhArabic-Bold.ttf"]

SIZE = 1080
GOLD = (255, 215, 130)
WHITE = (255, 255, 255)
SHADOW = (0, 0, 0)

# شدة التعتيم فوق فيديو الخلفية (0 شفاف تماما - 255 أسود تماما)
OVERLAY_DARKNESS = 120

# ألوان حسب الفئة (صباح / ظهر / مسا)
THEMES = {
    "morning":   {"top": (255, 205, 112), "bottom": (255, 149, 90),  "label": "ذِكْرُ الصَّباح"},
    "afternoon": {"top": (110, 190, 210), "bottom": (43, 122, 154),  "label": "ذِكْرُ الظَّهِيرَة"},
    "evening":   {"top": (72, 61, 139),   "bottom": (25, 25, 60),    "label": "ذِكْرُ المَساء"},
    "general":   {"top": (46, 125, 100),  "bottom": (18, 60, 50),    "label": "أَسْمَاءُ اللهِ الحُسْنَى"},
}


def _find_font(candidates):
    for name in candidates:
        for d in FONT_DIRS:
            path = os.path.join(d, name)
            if os.path.isfile(path):
                return path
    raise FileNotFoundError(f"لم يوجد أي خط من: {candidates} داخل {FONT_DIRS}")


def _font(candidates, size):
    return ImageFont.truetype(_find_font(candidates), int(size))


def _vertical_gradient(size, top_color, bottom_color):
    img = Image.new("RGB", size, top_color)
    draw = ImageDraw.Draw(img)
    h = size[1]
    for y in range(h):
        ratio = y / h
        r = int(top_color[0] * (1 - ratio) + bottom_color[0] * ratio)
        g = int(top_color[1] * (1 - ratio) + bottom_color[1] * ratio)
        b = int(top_color[2] * (1 - ratio) + bottom_color[2] * ratio)
        draw.line([(0, y), (size[0], y)], fill=(r, g, b))
    return img


def _text_width(draw, text, font):
    bbox = draw.textbbox((0, 0), text, font=font, direction="rtl")
    return bbox[2] - bbox[0]


def _wrap_arabic(draw, text, font, max_width):
    """يقسم النص العربي لأسطر بحيث يدخل فـ max_width."""
    words = text.split(" ")
    lines, current = [], ""
    for word in words:
        trial = (current + " " + word).strip()
        if _text_width(draw, trial, font) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def _draw_centered(draw, text, font, y, width, fill, shadow_offset=3):
    """يرسم نصا في وسط الصورة مع ظل خفيف لتحسين القراءة."""
    w = _text_width(draw, text, font)
    x = (width - w) / 2
    if shadow_offset:
        draw.text((x + shadow_offset, y + shadow_offset), text, font=font,
                  fill=SHADOW, direction="rtl")
    draw.text((x, y), text, font=font, fill=fill, direction="rtl")


def _draw_divider(draw, cx, y, scale):
    """فاصل زخرفي: خطان ومعيّن ذهبي في الوسط."""
    half = int(150 * scale)
    gap = int(22 * scale)
    d = int(11 * scale)
    draw.line([(cx - half, y), (cx - gap, y)], fill=GOLD, width=2)
    draw.line([(cx + gap, y), (cx + half, y)], fill=GOLD, width=2)
    draw.polygon([(cx, y - d), (cx + d, y), (cx, y + d), (cx - d, y)], fill=GOLD)


def _split_name_and_meaning(text):
    """'الرَّحْمَنُ — واسع الرحمة…' → ('الرَّحْمَنُ', 'واسع الرحمة…')"""
    for sep in (" — ", " - ", " – "):
        if sep in text:
            name, meaning = text.split(sep, 1)
            return name.strip(), meaning.strip()
    return None, text.strip()


def generate_dua_image(text, category="general", source="", output_path="output.png",
                       width=SIZE, height=SIZE, transparent=False):
    theme = THEMES.get(category, THEMES["general"])
    scale = width / SIZE

    if transparent:
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rectangle([0, 0, width, height], fill=(0, 0, 0, OVERLAY_DARKNESS))
    else:
        img = _vertical_gradient((width, height), theme["top"], theme["bottom"])
        draw = ImageDraw.Draw(img)

    # إطار زخرفي مزدوج ذهبي
    m1, m2 = int(40 * scale), int(58 * scale)
    draw.rectangle([m1, m1, width - m1, height - m1], outline=GOLD, width=3)
    draw.rectangle([m2, m2, width - m2, height - m2], outline=(*GOLD, 150), width=1)

    # العنوان العلوي
    title_font = _font(TITLE_FONT_CANDIDATES, 54 * scale)
    label_y = int(height * 0.10)
    _draw_centered(draw, theme["label"], title_font, label_y, width, GOLD, shadow_offset=2)

    # الفاصل
    divider_y = label_y + int(54 * scale * 1.9)
    _draw_divider(draw, width // 2, divider_y, scale)

    # منطقة النص
    max_text_width = width - int(240 * scale)
    zone_top = divider_y + int(80 * scale)
    zone_bottom = int(height * 0.82)
    zone_height = zone_bottom - zone_top

    name, meaning = _split_name_and_meaning(text)

    blocks = []  # (text, font, color, line_height)
    total_h = 0

    if name:
        # الاسم: أكبر حجم يدخل في العرض
        name_size = int(190 * scale)
        while name_size > 60:
            name_font = _font(NAME_FONT_CANDIDATES, name_size)
            if _text_width(draw, name, name_font) <= max_text_width:
                break
            name_size -= 6
        name_lh = int(name_size * 1.55)
        blocks.append((name, name_font, GOLD, name_lh))
        total_h += name_lh + int(40 * scale)  # فراغ بين الاسم والشرح

    # الشرح (أو النص كاملا إن لم يكن فيه فاصل): أكبر حجم يدخل في الارتفاع المتبقي
    body_size = int((64 if name else 76) * scale)
    remaining = zone_height - total_h
    while body_size > 28:
        body_font = _font(BODY_FONT_CANDIDATES if name else NAME_FONT_CANDIDATES, body_size)
        lines = _wrap_arabic(draw, meaning, body_font, max_text_width)
        body_lh = int(body_size * 1.75)
        if body_lh * len(lines) <= remaining:
            break
        body_size -= 2
    for line in lines:
        blocks.append((line, body_font, WHITE, body_lh))
    total_h += body_lh * len(lines)

    y = zone_top + max(0, (zone_height - total_h) / 2)
    first = True
    for line_text, font, color, lh in blocks:
        _draw_centered(draw, line_text, font, y, width, color)
        y += lh
        if first and name:
            y += int(40 * scale)
        first = False

    # الفاصل السفلي + المصدر
    if source:
        bottom_div_y = height - int(height * 0.165)
        _draw_divider(draw, width // 2, bottom_div_y, scale * 0.7)
        source_font = _font(BODY_FONT_CANDIDATES, 38 * scale)
        _draw_centered(draw, f"« {source} »", source_font,
                       height - int(height * 0.145), width, GOLD, shadow_offset=2)

    img.save(output_path, "PNG")
    return output_path


if __name__ == "__main__":
    generate_dua_image(
        "الرَّحْمَنُ — واسع الرحمة التي تشمل جميع الخلق في الدنيا",
        category="morning",
        source="أسماء الله الحسنى",
        output_path=os.path.join(BASE_DIR, "test_output.png"),
        width=1080,
        height=1920,
    )
    print("saved test_output.png")
