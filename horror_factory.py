
import os
import json
import time
import random
import asyncio
import urllib.parse
import requests
import edge_tts
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
from moviepy import ImageClip, AudioFileClip, concatenate_videoclips

OUT_DIR = "output_video"
os.makedirs(OUT_DIR, exist_ok=True)

STYLE_PROMPT = (
    "2D dark vector horror illustration style, analog horror aesthetic, "
    "creepy shadows, stark contrast, eerie night lighting, cinematic framing, "
    "no text, no watermark, detailed background"
)

def generate_script(topic, num_scenes=30):
    print(f"[1/4] AI ssenariy tuzmoqda ({num_scenes} ta sahna)...")
    prompt = f"""
Create a viral YouTube Analog Horror 'Survive 7 Nights / 7 Rules' video script about: "{topic}".
Split the story into EXACTLY {num_scenes} short scenes (each scene 5-8 seconds of narration).
Structure:
- Intro warning (Night 1 starts)
- 7 terrifying, escalating midnight rules (Rule #1 to Rule #7) across Nights 1 to 7, where Rule #7 is the hardest/deadliest.
- Eerie suspenseful ending.

Return ONLY valid JSON array of objects, NO markdown, NO extra text:
[
  {{
    "scene": 1,
    "overlay": "NIGHT 1 | 00:14 AM",
    "narration": "Creepy calm narrator line with dramatic pauses...",
    "visual": "Detailed 2D dark horror scene description in English"
  }}
]
"""
    url = "https://pollinations.ai"
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "model": "openai",
        "jsonMode": True
    }
    resp = requests.post(url, json=payload, timeout=90)
    raw = resp.text.strip()
    if "```" in raw:
        raw = raw.split("```")[1].replace("json", "", 1).strip()
    scenes = json.loads(raw)
    with open(os.path.join(OUT_DIR, "script.json"), "w", encoding="utf-8") as f:
        json.dump(scenes, f, ensure_ascii=False, indent=2)
    return scenes

def download_image(visual_prompt, idx):
    img_path = os.path.join(OUT_DIR, f"scene_{idx:03d}.png")
    full_prompt = f"{visual_prompt}, {STYLE_PROMPT}"
    encoded = urllib.parse.quote(full_prompt)
    seed = random.randint(1, 999999)
    url = f"https://pollinations.ai{encoded}?width=1280&height=720&nologo=true&seed={seed}"
    for _ in range(3):
        try:
            r = requests.get(url, timeout=60)
            if r.status_code == 200 and len(r.content) > 5000:
                with open(img_path, "wb") as f:
                    f.write(r.content)
                return img_path
        except Exception:
            time.sleep(2)
    # Fallback qora kadr
    Image.new("RGB", (1280, 720), (10, 10, 15)).save(img_path)
    return img_path

async def make_tts(text, idx, voice="en-US-ChristopherNeural"):
    audio_path = os.path.join(OUT_DIR, f"voice_{idx:03d}.mp3")
    communicate = edge_tts.Communicate(text, voice, rate="-8%", pitch="-6Hz")
    await communicate.save(audio_path)
    return audio_path

def apply_vhs_and_overlay(img_path, overlay_text, scene_num):
    img = Image.open(img_path).convert("RGB").resize((1280, 720))
    img = ImageEnhance.Contrast(img).enhance(1.25)
    img = ImageEnhance.Brightness(img).enhance(0.85)

    # VHS scanlines & grain
    arr = np.array(img, dtype=np.int16)
    arr[::3, :, :] -= 22
    noise = np.random.randint(-12, 12, arr.shape, dtype=np.int16)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)

    draw = ImageDraw.Draw(img)
    try:
        font_big = ImageFont.truetype("arialbd.ttf", 34)
        font_small = ImageFont.truetype("arial.ttf", 24)
    except Exception:
        font_big = ImageFont.load_default()
        font_small = ImageFont.load_default()

    # Yuqori chap burchakda REC belgisi
    draw.ellipse((45, 38, 65, 58), fill=(220, 20, 20))
    draw.text((75, 35), f"REC  |  CAM-0{scene_num % 4 + 1}", fill=(230, 230, 230), font=font_small)

    # Pastki qismda Qoida / Night overlay
    if overlay_text:
        draw.rectangle((40, 610, 1240, 680), fill=(0, 0, 0))
        draw.text((60, 625), overlay_text.upper(), fill=(255, 60, 60), font=font_big)

    out_path = os.path.join(OUT_DIR, f"frame_{scene_num:03d}.png")
    img.save(out_path)
    return out_path

def build_video(scenes, voice):
    clips = []
    total = len(scenes)
    for i, sc in enumerate(scenes, 1):
        print(f"[2-3/4] Sahna {i}/{total} tayyorlanmoqda...")
        raw_img = download_image(sc.get("visual", "dark creepy hallway"), i)
        styled_img = apply_vhs_and_overlay(raw_img, sc.get("overlay", ""), i)
        audio_file = asyncio.run(make_tts(sc.get("narration", "..."), i, voice))

        audio = AudioFileClip(audio_file)
        dur = max(audio.duration + 0.4, 4.5)

        # Ken Burns (sekin Zoom-In pseudo-animation)
        clip = (
            ImageClip(styled_img)
            .with_duration(dur)
            .resized(lambda t: 1.0 + 0.06 * (t / dur))
            .with_position(("center", "center"))
            .with_audio(audio)
        )
        clips.append(clip)

    print("[4/4] Barcha sahnalar final MP4 videoga yig'ilmoqda...")
    final = concatenate_videoclips(clips, method="compose")
    final_path = os.path.join(OUT_DIR, "FINAL_ANALOG_HORROR.mp4")
    final.write_videofile(final_path, fps=24, codec="libx264", audio_codec="aac")
    print(f"\nTAYYOR! Video saqlandi: {os.path.abspath(final_path)}")

if __name__ == "__main__":
    print("==========================================")
    print("  ANALOG HORROR 7-NIGHTS AUTO GENERATOR")
    print("==========================================")
    topic = input("Video mavzusini yozing (masalan: If Your Sister Counts to Ten Twice): ").strip()
    if not topic:
        topic = "If Your Family Ever Checks On You At Night - Survive All 7 Nights"
    scenes_count = input("Nechta sahna bo'lsin? (masalan: 20 yoki 80, default=25): ").strip()
    num_scenes = int(scenes_count) if scenes_count.isdigit() else 25

    print("\nTilni tanlang: 1 = Ingliz (viral), 2 = Rus, 3 = O'zbek")
    lang = input("Tanlov (1/2/3): ").strip()
    voice = "en-US-ChristopherNeural"
    if lang == "2":
        voice = "ru-RU-DmitryNeural"
    elif lang == "3":
        voice = "uz-UZ-SardorNeural"

    scenes = generate_script(topic, num_scenes)
    build_video(scenes, voice)
    input("\nTugadi! Chiqish uchun Enter bosing...")

