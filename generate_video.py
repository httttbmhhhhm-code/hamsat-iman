"""
generate_video.py — قناة أسماء الله الحسنى
يولّد فيديو عمودي (1080x1920) للاسم:
- الخلفية: فيديو يُختار عشوائيا من assets الخاصة بـ GitHub Release (tag = backgrounds)
- فوقه طبقة شفافة فيها النص (مع تعتيم خفيف ليبقى النص مقروءا)
- الصوت: تلاوة ثابتة (assets/quran_background.mp3)
إذا فشل جلب الخلفية لأي سبب، يرجع تلقائيا للخلفية المتدرجة القديمة (Ken Burns).
"""
import os
import random
import subprocess

import requests

from generate_image import generate_dua_image

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
FPS = 30

QURAN_AUDIO_PATH = os.path.join(BASE_DIR, "assets", "quran_background.mp3")

MIN_DURATION_SECONDS = 15
MAX_DURATION_SECONDS = 59

# Release الذي تضع فيه فيديوهات الخلفية (لا تستعمل "media-storage" لأن publish.py يحذف منه القديم!)
BACKGROUND_RELEASE_TAG = os.environ.get("BACKGROUND_RELEASE_TAG", "backgrounds")
BACKGROUND_EXTENSIONS = (".mp4", ".mov", ".m4v", ".webm")

GITHUB_REPOSITORY = os.environ.get("GITHUB_REPOSITORY")
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")
GH_API_BASE = "https://api.github.com"


def _probe_duration(path):
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1",
        path,
    ]
    result = subprocess.run(cmd, check=True, capture_output=True, text=True)
    return float(result.stdout.strip())


def _get_audio_duration(audio_path):
    return _probe_duration(audio_path)


# ==================== جلب خلفية عشوائية من GitHub Release ====================

def download_random_background(dest_dir):
    """يختار فيديو عشوائيا من assets الـ Release ويحمّله. يرجع المسار المحلي."""
    if not GITHUB_REPOSITORY:
        raise RuntimeError("GITHUB_REPOSITORY غير معرّف")

    headers = {"Accept": "application/vnd.github+json"}
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    url = f"{GH_API_BASE}/repos/{GITHUB_REPOSITORY}/releases/tags/{BACKGROUND_RELEASE_TAG}"
    resp = requests.get(url, headers=headers, timeout=20)
    resp.raise_for_status()
    assets = [
        a for a in resp.json().get("assets", [])
        if a["name"].lower().endswith(BACKGROUND_EXTENSIONS)
    ]
    if not assets:
        raise RuntimeError(f"لا توجد فيديوهات خلفية في الـ Release '{BACKGROUND_RELEASE_TAG}'")

    asset = random.choice(assets)
    print(f"🎬 الخلفية المختارة: {asset['name']} (من أصل {len(assets)})")

    dl_headers = {"Accept": "application/octet-stream"}
    if GITHUB_TOKEN:
        dl_headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    dl_url = asset["url"] if GITHUB_TOKEN else asset["browser_download_url"]

    local_path = os.path.join(dest_dir, f"bg_{asset['id']}_{asset['name']}")
    with requests.get(dl_url, headers=dl_headers, stream=True, timeout=120, allow_redirects=True) as r:
        r.raise_for_status()
        with open(local_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
    return local_path


# ==================== فيديو بخلفية فيديو ====================

def _generate_video_with_background(text, category, source, output_path, duration, bg_path):
    overlay_path = output_path.replace(".mp4", "_overlay.png")
    generate_dua_image(
        text,
        category=category,
        source=source,
        output_path=overlay_path,
        width=VIDEO_WIDTH,
        height=VIDEO_HEIGHT,
        transparent=True,
    )

    # نقطة بداية عشوائية داخل الخلفية إذا كانت أطول من المطلوب
    start = 0.0
    try:
        bg_duration = _probe_duration(bg_path)
        if bg_duration > duration + 1:
            start = random.uniform(0, bg_duration - duration - 0.5)
    except Exception:
        pass

    filter_complex = (
        f"[0:v]scale={VIDEO_WIDTH}:{VIDEO_HEIGHT}:force_original_aspect_ratio=increase,"
        f"crop={VIDEO_WIDTH}:{VIDEO_HEIGHT},setsar=1,fps={FPS}[bg];"
        f"[bg][1:v]overlay=0:0:format=auto,format=yuv420p[v]"
    )

    cmd = [
        "ffmpeg", "-y",
        "-stream_loop", "-1", "-ss", f"{start:.2f}", "-i", bg_path,
        "-loop", "1", "-framerate", str(FPS), "-i", overlay_path,
        "-stream_loop", "-1", "-i", QURAN_AUDIO_PATH,
        "-filter_complex", filter_complex,
        "-map", "[v]", "-map", "2:a",
        "-t", str(duration),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k",
        output_path,
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True)
    finally:
        if os.path.exists(overlay_path):
            os.remove(overlay_path)
    return output_path


# ==================== الطريقة القديمة (احتياطية) ====================

def _generate_gradient_video(text, category, source, output_path, duration):
    tmp_image = output_path.replace(".mp4", "_source.png")
    upscale = 1.15
    generate_dua_image(
        text,
        category=category,
        source=source,
        output_path=tmp_image,
        width=int(VIDEO_WIDTH * upscale),
        height=int(VIDEO_HEIGHT * upscale),
    )

    total_frames = int(duration * FPS)
    zoompan_filter = (
        f"zoompan=z='min(zoom+0.0007,1.08)':"
        f"d={total_frames}:"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"s={VIDEO_WIDTH}x{VIDEO_HEIGHT}:fps={FPS},"
        f"format=yuv420p"
    )
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", tmp_image,
        "-stream_loop", "-1", "-i", QURAN_AUDIO_PATH,
        "-vf", zoompan_filter,
        "-t", str(duration),
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        output_path,
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True)
    finally:
        if os.path.exists(tmp_image):
            os.remove(tmp_image)
    return output_path


def generate_dua_video(text, category="general", source="", output_path="output.mp4"):
    if not os.path.isfile(QURAN_AUDIO_PATH):
        raise FileNotFoundError(
            f"المقطع الصوتي الثابت غير موجود: {QURAN_AUDIO_PATH}\n"
            "تأكد من وضع ملف التلاوة في هذا المسار (أو بدّل QURAN_AUDIO_PATH أعلاه)."
        )

    audio_duration = _get_audio_duration(QURAN_AUDIO_PATH)
    duration = max(MIN_DURATION_SECONDS, min(audio_duration, MAX_DURATION_SECONDS))

    bg_path = None
    try:
        bg_path = download_random_background(os.path.dirname(os.path.abspath(output_path)))
        return _generate_video_with_background(text, category, source, output_path, duration, bg_path)
    except Exception as e:
        print(f"⚠️  تعذّر استعمال خلفية الفيديو ({e}). سنستعمل الخلفية المتدرجة الاحتياطية.")
        return _generate_gradient_video(text, category, source, output_path, duration)
    finally:
        if bg_path and os.path.exists(bg_path):
            os.remove(bg_path)


if __name__ == "__main__":
    generate_dua_video(
        "اللَّهُ — الجامع لمعاني الألوهية كلها، المستحق للعبادة وحده",
        category="morning",
        source="أسماء الله الحسنى",
        output_path=os.path.join(BASE_DIR, "test_video.mp4"),
    )
    print("saved test_video.mp4")
