#!/usr/bin/env python3
"""End-to-end generator for 'Astral Age: The Seventh Prism' (60s 9:16 80s New Age space magic pilot).

Pipeline:
1. Generates 8 cohesive 9:16 1980s New Age airbrushed space-magic fantasy scenes
   via Z-Image-Turbo (with FLUX.1-schnell fallback), using a shared style and character bible.
2. Animates every scene into a continuous 7.5-second 1080x1920 30fps shot with:
   - smooth Ken Burns camera motion (zoom, crane, drift) with overscan margin,
   - subtle rotating sacred-geometry chrome/gold sigil rings where appropriate,
   - drifting multi-depth 4-point airbrushed starlight sparkles and stardust motes,
   - gentle breathing arcane light bloom synchronized to the score,
   - smooth luminous starlight dissolves between scenes,
   - crisp 1980s brushed-chrome title lockup on the closing Scene 8.
3. Synthesizes an original 60.0-second stereo 80s New Age cosmic synth soundtrack (audio_synth.py).
4. Muxes H.264 + AAC into video.mp4 (1080x1920, 60.0s) and extracts keyframes.jpg
   using the exact ffprobe/ffmpeg commands from RULES.txt.
"""

from __future__ import annotations

import argparse
import io
import json
import logging
import math
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from audio_synth import synthesize_soundtrack

logger = logging.getLogger(__name__)

WIDTH = 1080
HEIGHT = 1920
FPS = 30
SCENE_DURATION_SEC = 7.5
NUM_SCENES = 8
TOTAL_DURATION_SEC = SCENE_DURATION_SEC * NUM_SCENES  # 60.0s
DISSOLVE_SEC = 0.45

ZIMG_BASE = "https://tongyi-mai-z-image-turbo.hf.space"
FLUX_BASE = "https://black-forest-labs-flux-1-schnell.hf.space"
AIHORDE_BASE = "https://aihorde.net/api/v2"
AIHORDE_HEADERS = {
    "apikey": "0000000000",
    "Content-Type": "application/json",
    "Client-Agent": "astral-age-makefun:1.0:generator",
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)",
}

STYLE_BIBLE = (
    "1980s New Age hand-painted airbrushed space magic fantasy illustration, "
    "lush vintage 1984 painted animation key art and fantasy airbrush artwork, "
    "deep cosmic indigo, radiant magenta, electric turquoise, amethyst violet, and warm brushed chrome-gold lighting, "
    "glowing astronomical sigils, faceted crystals, delicate airbrush starlight blooms, rich painterly brushstroke texture, "
    "sharp cinematic vertical 9:16 framing, unsigned clean full-bleed artwork, "
    "no text, no words, no signature, no watermark, no logos, no borders"
)

HERO_BIBLE = (
    "an original illustrated young hooded star-traveller with wavy chestnut hair beneath a deep midnight-violet velvet hood, "
    "luminous glowing pale-cyan eyes, wearing a midnight-violet velvet cloak trimmed with ornate glowing gold-and-turquoise "
    "moon-and-star astronomical embroidery and a round glowing turquoise-and-gold medallion clasp"
)

COMPANION_BIBLE = (
    "an original luminous celestial owl-like familiar sculpted from mirror-polished silver chrome "
    "and glowing translucent amethyst crystal feathers, with sparkling cyan starlight eyes "
    "and a tiny floating halo of golden arcane rune rings"
)

VILLAIN_BIBLE = (
    "an original towering cosmic sorcerer forged from faceted black obsidian armor and gleaming mirror-chrome geometric plates, "
    "faceless dark helm split by a blazing neon magenta horizontal light visor, "
    "crowned by a levitating shattered halo of crimson-magenta plasma triangles"
)


@dataclass(frozen=True)
class SceneSpec:
    index: int
    slug: str
    seed: int
    prompt: str
    # Camera motion: (start_scale, end_scale, pan_x0, pan_y0, pan_x1, pan_y1) in normalized -1..1 offsets
    cam: tuple[float, float, float, float, float, float]
    # Optional subtle rotating sacred-geometry sigil overlay: (cx_frac, cy_frac, radius_frac, alpha, tint_rgb)
    sigil: tuple[float, float, float, float, tuple[int, int, int]] | None
    star_density: int


SCENES: list[SceneSpec] = [
    SceneSpec(
        index=1,
        slug="01_hook_traveller",
        seed=198401,
        prompt=(
            f"{STYLE_BIBLE}. Dramatic heroic medium close-up opening shot of {HERO_BIBLE}, "
            "facing forward with commanding presence, right hand raised cleanly beneath a levitating multifaceted "
            "amethyst-and-turquoise diamond crystal encircled by spinning brushed-chrome sacred geometry rings "
            "and radiant golden astronomical runes; behind them swirls a breathtaking magenta, violet, and cyan "
            "spiral cosmic nebula with a luminous ringed gas giant casting a vertical beam of turquoise starlight"
        ),
        cam=(1.04, 1.12, 0.0, 0.02, 0.0, -0.02),
        sigil=(0.50, 0.65, 0.22, 0.22, (120, 245, 255)),
        star_density=55,
    ),
    SceneSpec(
        index=2,
        slug="02_crystal_citadel",
        seed=198402,
        prompt=(
            f"{STYLE_BIBLE}. Epic wide establishing vista from a three-quarter rear angle: {HERO_BIBLE} "
            "seen from behind standing on a gleaming silver-chrome and obsidian star-bridge in the lower foreground, "
            "gazing out across a colossal floating 1980s space-magic citadel of towering translucent amethyst crystal spires, "
            "suspended brushed-chrome pyramids, cascading waterfalls of liquid cyan starlight, and immense glowing "
            "turquoise orbital halos drifting beneath a sweeping cosmic indigo and magenta nebula sky"
        ),
        cam=(1.04, 1.11, -0.03, 0.02, 0.03, -0.03),
        sigil=None,
        star_density=70,
    ),
    SceneSpec(
        index=3,
        slug="03_awakening_familiar",
        seed=198403,
        prompt=(
            f"{STYLE_BIBLE}. Dynamic medium two-shot inside an ancient domed Astral Observatory of dark polished obsidian "
            "and towering floating brass-and-chrome astrolabe arches open to the starry cosmos above: "
            f"{HERO_BIBLE} extends both hands toward a blazing concentric golden-cyan spell mandala floating midair, "
            f"and from the radiant center of the spell emerges {COMPANION_BIBLE}, spreading iridescent crystal prism wings "
            "in a dramatic burst of neon turquoise and warm gold stardust sparks"
        ),
        cam=(1.05, 1.13, 0.02, 0.01, -0.02, -0.02),
        sigil=(0.36, 0.63, 0.20, 0.22, (255, 225, 130)),
        star_density=65,
    ),
    SceneSpec(
        index=4,
        slug="04_chrome_skiff",
        seed=198404,
        prompt=(
            f"{STYLE_BIBLE}. Sweeping dynamic space-adventure shot: {HERO_BIBLE} standing heroically at the prow "
            "of a sleek 1980s retro-futuristic brushed silver-chrome crescent solar skiff with glowing translucent "
            "magenta-and-cyan energy sails, gliding swiftly down a winding luminous river of iridescent stardust "
            "and neon aurora ribbons through a cosmic canyon of levitating amethyst crystal asteroids, "
            f"while {COMPANION_BIBLE} soars gracefully alongside the skiff's glowing prow"
        ),
        cam=(1.05, 1.12, -0.04, 0.02, 0.04, -0.02),
        sigil=None,
        star_density=75,
    ),
    SceneSpec(
        index=5,
        slug="05_eclipse_archon",
        seed=198405,
        prompt=(
            f"{STYLE_BIBLE}. Dramatic looming low-angle villain reveal with deep obsidian, electric neon magenta, "
            f"and stormy violet-amber lighting: {VILLAIN_BIBLE} levitating high above a fractured ancient crystal "
            "star-temple, chrome-armored arms outstretched wide as jagged bolts of violet-magenta plasma lightning "
            "arc from his gauntlets to crack open a massive glowing turquoise crystal moon in the tempestuous nebula sky, "
            "sending shards of luminous crystal and glowing arcane runes drifting downward"
        ),
        cam=(1.04, 1.13, 0.0, 0.04, 0.0, -0.03),
        sigil=(0.50, 0.14, 0.22, 0.20, (120, 245, 255)),
        star_density=50,
    ),
    SceneSpec(
        index=6,
        slug="06_astral_duel",
        seed=198406,
        prompt=(
            f"{STYLE_BIBLE}. High-energy vertical diagonal magical climax battle above deep cosmic space: "
            f"in the lower foreground on a jagged amethyst crystal ledge, {HERO_BIBLE} with indigo cloak billowing "
            "raises a sleek chrome crystal-tipped prism staff firing a blinding beam of golden-cyan starlight upward "
            f"while {COMPANION_BIBLE} dives beside them trailing neon turquoise sigil rings; "
            f"high in the upper cosmic sky {VILLAIN_BIBLE} unleashes a storm of jagged electric-magenta void lightning "
            "that collides mid-frame with the starlight beam in a blazing concentric explosion of sacred geometry and sparks"
        ),
        cam=(1.05, 1.13, 0.02, 0.03, -0.02, -0.03),
        sigil=(0.44, 0.54, 0.20, 0.24, (255, 235, 150)),
        star_density=80,
    ),
    SceneSpec(
        index=7,
        slug="07_prism_stargate",
        seed=198407,
        prompt=(
            f"{STYLE_BIBLE}. Transcendent wide cosmic miracle shot: high above floating amethyst crystal monoliths "
            "and starlit cloud terraces, the healed crystal moon transforms into a colossal radiant Astral Stargate "
            "built of three immense concentric brushed-chrome rings etched with glowing golden-cyan arcane sigils, "
            "pouring a dazzling iridescent prism vortex of airbrushed turquoise, magenta, and gold starlight beams "
            "across the deep cosmos while two tiny glowing silhouettes of the hooded traveller and crystal owl hover in wonder"
        ),
        cam=(1.03, 1.12, 0.0, 0.02, 0.0, -0.02),
        sigil=(0.50, 0.17, 0.24, 0.24, (255, 230, 150)),
        star_density=85,
    ),
    SceneSpec(
        index=8,
        slug="08_astral_finale",
        seed=198408,
        prompt=(
            f"{STYLE_BIBLE}. Iconic heroic closing pilot portrait: {HERO_BIBLE} framed in upper-middle vertical composition "
            "turning toward the viewer with resolute luminous cyan eyes, holding the newly awakened blazing golden-cyan "
            f"crystal prism aloft, with {COMPANION_BIBLE} perched gleaming beside their shoulder; "
            "behind them the colossal glowing brushed-chrome Astral Stargate blazes open into an uncharted galaxy of "
            "radiant magenta and turquoise nebulae; keep the bottom fifth of the frame clean dark deep-space starfield"
        ),
        cam=(1.04, 1.11, 0.0, -0.01, 0.0, 0.02),
        sigil=(0.24, 0.25, 0.15, 0.20, (140, 250, 255)),
        star_density=70,
    ),
]


def _fetch_gradio_image(base_url: str, endpoint: str, payload_data: list, timeout_sec: int = 120) -> Image.Image:
    req = urllib.request.Request(
        f"{base_url}/gradio_api/call/{endpoint}",
        data=json.dumps({"data": payload_data}).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        event_id = json.loads(resp.read())["event_id"]

    sse_req = urllib.request.Request(
        f"{base_url}/gradio_api/call/{endpoint}/{event_id}",
        headers={"User-Agent": "Mozilla/5.0"},
    )
    with urllib.request.urlopen(sse_req, timeout=timeout_sec) as resp2:
        sse_text = resp2.read().decode("utf-8", "replace")

    img_url = None
    for line in sse_text.splitlines():
        if not line.startswith("data: "):
            continue
        try:
            data = json.loads(line[6:])
        except json.JSONDecodeError:
            continue
        if isinstance(data, list) and data:
            first = data[0]
            if isinstance(first, dict) and first.get("url"):
                img_url = first["url"]
            elif isinstance(first, list) and first and isinstance(first[0], dict):
                entry = first[0].get("image") or first[0]
                if isinstance(entry, dict) and entry.get("url"):
                    img_url = entry["url"]

    if not img_url:
        raise RuntimeError(f"Gradio call to {base_url}/{endpoint} returned no image URL: {sse_text[-300:]}")

    img_req = urllib.request.Request(img_url, headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(img_req, timeout=45).read()
    return Image.open(io.BytesIO(raw)).convert("RGB")


def generate_scene_image(scene: SceneSpec, out_path: Path, backend: str = "zimg") -> Path:
    """Generate one vertical 9:16 scene painting deterministically by seed."""
    logger.info("Generating Scene %d (%s, seed=%d, backend=%s)...", scene.index, scene.slug, scene.seed, backend)
    last_err: Exception | None = None
    for attempt in range(1, 4):
        try:
            if backend == "zimg":
                img = _fetch_gradio_image(
                    ZIMG_BASE,
                    "generate",
                    [scene.prompt, "720x1280 ( 9:16 )", scene.seed, 8, 3.0, False, []],
                )
            else:
                img = _fetch_gradio_image(
                    FLUX_BASE,
                    "infer",
                    [scene.prompt, scene.seed, False, 768, 1344, 4],
                )
            out_path.parent.mkdir(parents=True, exist_ok=True)
            img.save(out_path, format="PNG")
            logger.info("Saved Scene %d -> %s (%dx%d)", scene.index, out_path, img.width, img.height)
            return out_path
        except Exception as exc:
            last_err = exc
            logger.warning("Attempt %d failed for scene %d (%s): %s", attempt, scene.index, backend, exc)
            time.sleep(2.5 * attempt)
            if attempt == 2 and backend == "zimg":
                logger.info("Falling back to FLUX.1-schnell for scene %d", scene.index)
                backend = "flux"
    raise RuntimeError(f"Failed to generate scene {scene.index}: {last_err}")


def _make_sigil_layer(size: int, tint: tuple[int, int, int]) -> Image.Image:
    """Render a crisp anti-aliased glowing sacred-geometry chrome/arcane sigil wheel."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    cx = cy = size / 2.0
    r_outer = size * 0.44
    r_mid = size * 0.35
    r_inner = size * 0.24

    bright = (*tint, 235)
    soft = (*tint, 140)
    white_core = (255, 255, 255, 210)

    # Concentric precision rings
    for r, col, w in [
        (r_outer, bright, 3),
        (r_outer * 0.94, soft, 2),
        (r_mid, bright, 2),
        (r_inner, soft, 2),
    ]:
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=col, width=w)

    # Inscribed dual hexagram / star geometry
    for offset_deg in (0.0, 30.0):
        pts = []
        for k in range(6):
            ang = math.radians(offset_deg + k * 60.0)
            pts.append((cx + r_mid * math.cos(ang), cy + r_mid * math.sin(ang)))
        draw.polygon(pts, outline=soft, width=2)
        for k in range(3):
            draw.line([pts[k], pts[k + 3]], fill=(*tint, 90), width=1)

    # Inscribed upright + inverted triangles (classic 80s New Age arcane geometry)
    for offset_deg in (-90.0, 90.0):
        tri = [
            (cx + r_outer * 0.93 * math.cos(math.radians(offset_deg + k * 120.0)),
             cy + r_outer * 0.93 * math.sin(math.radians(offset_deg + k * 120.0)))
            for k in range(3)
        ]
        draw.polygon(tri, outline=bright, width=2)

    # 24 celestial tick marks and 8 cardinal starlight nodes
    for k in range(24):
        ang = math.radians(k * 15.0)
        r0 = r_outer * (0.94 if k % 3 else 0.89)
        r1 = r_outer * 1.02
        draw.line(
            [(cx + r0 * math.cos(ang), cy + r0 * math.sin(ang)),
             (cx + r1 * math.cos(ang), cy + r1 * math.sin(ang))],
            fill=white_core if k % 3 == 0 else soft,
            width=2 if k % 3 == 0 else 1,
        )
        if k % 3 == 0:
            nx = cx + r_outer * math.cos(ang)
            ny = cy + r_outer * math.sin(ang)
            draw.ellipse((nx - 4, ny - 4, nx + 4, ny + 4), fill=white_core)

    # Soft luminous glow bloom copy blended underneath
    glow = img.filter(ImageFilter.GaussianBlur(radius=max(4, size // 55)))
    combined = Image.alpha_composite(glow, img)
    return combined


def _load_font(candidates: Sequence[str], size: int) -> ImageFont.FreeTypeFont:
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _make_chrome_title_overlay(width: int = WIDTH, height: int = HEIGHT) -> Image.Image:
    """Create a crisp 1980s metallic horizon-chrome pilot title lockup for Scene 8."""
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    title_text = "ASTRAL AGE"
    subtitle_text = "THE SEVENTH PRISM"

    title_font = _load_font(
        [
            "/System/Library/Fonts/Supplemental/Copperplate.ttc",
            "/System/Library/Fonts/Supplemental/Futura.ttc",
            "/System/Library/Fonts/Optima.ttc",
        ],
        size=126,
    )
    sub_font = _load_font(
        [
            "/System/Library/Fonts/Supplemental/Futura.ttc",
            "/System/Library/Fonts/Avenir Next.ttc",
            "/System/Library/Fonts/Optima.ttc",
        ],
        size=34,
    )

    # Subtle bottom atmospheric scrim so text pops crisply over any starfield
    scrim = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    scrim_arr = np.zeros((height, width, 4), dtype=np.uint8)
    y_start = int(height * 0.72)
    ys = np.linspace(0.0, 1.0, height - y_start, dtype=np.float32)
    alpha_grad = (np.power(ys, 1.6) * 185.0).astype(np.uint8)
    scrim_arr[y_start:, :, 0] = 8
    scrim_arr[y_start:, :, 1] = 4
    scrim_arr[y_start:, :, 2] = 24
    scrim_arr[y_start:, :, 3] = alpha_grad[:, None]
    scrim = Image.fromarray(scrim_arr, mode="RGBA")
    overlay = Image.alpha_composite(overlay, scrim)

    # Build text mask for main title
    mask = Image.new("L", (width, height), 0)
    mdraw = ImageDraw.Draw(mask)
    bbox = mdraw.textbbox((0, 0), title_text, font=title_font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx = (width - tw) // 2 - bbox[0]
    ty = int(height * 0.805) - bbox[1]
    mdraw.text((tx, ty), title_text, fill=255, font=title_font)

    # Authentic 1980s airbrushed horizon-chrome gradient inside the title bounding box
    y0 = max(0, int(height * 0.805) - 6)
    y1 = min(height, int(height * 0.805) + th + 10)
    grad_arr = np.zeros((height, width, 4), dtype=np.uint8)
    span = max(1, y1 - y0)
    for y in range(y0, y1):
        u = (y - y0) / span
        if u < 0.30:
            # Upper sky chrome: deep cobalt -> electric cyan -> bright white
            f = u / 0.30
            r = int(45 + 210 * f)
            g = int(165 + 90 * f)
            b = int(255)
        elif u < 0.48:
            # Horizon specular flash -> crisp dark chrome horizon band
            f = (u - 0.30) / 0.18
            r = int(255 * (1 - f) + 28 * f)
            g = int(255 * (1 - f) + 18 * f)
            b = int(255 * (1 - f) + 64 * f)
        elif u < 0.72:
            # Lower neon magenta -> warm gold reflection
            f = (u - 0.48) / 0.24
            r = int(190 + 65 * f)
            g = int(45 + 155 * f)
            b = int(195 - 125 * f)
        else:
            # Bottom golden rim bounce
            f = (u - 0.72) / 0.28
            r = int(255)
            g = int(200 + 50 * f)
            b = int(70 + 160 * f)
        grad_arr[y, :, 0] = np.clip(r, 0, 255)
        grad_arr[y, :, 1] = np.clip(g, 0, 255)
        grad_arr[y, :, 2] = np.clip(b, 0, 255)
        grad_arr[y, :, 3] = 255

    chrome_fill = Image.fromarray(grad_arr, mode="RGBA")
    chrome_fill.putalpha(mask)

    # Outer neon magenta/cyan glow + crisp dark drop shadow
    glow_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow_layer)
    gdraw.text((tx, ty + 5), title_text, fill=(10, 4, 28, 230), font=title_font)
    glow_shadow = glow_layer.filter(ImageFilter.GaussianBlur(radius=8))

    neon_layer = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    ndraw = ImageDraw.Draw(neon_layer)
    ndraw.text((tx, ty), title_text, fill=(100, 230, 255, 190), font=title_font)
    neon_glow = neon_layer.filter(ImageFilter.GaussianBlur(radius=14))

    # Crisp thin gold/white bevel stroke
    bevel = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(bevel)
    bdraw.text((tx, ty), title_text, fill=(255, 255, 255, 0), font=title_font, stroke_width=3, stroke_fill=(245, 240, 255, 230))

    overlay = Image.alpha_composite(overlay, neon_glow)
    overlay = Image.alpha_composite(overlay, glow_shadow)
    overlay = Image.alpha_composite(overlay, bevel)
    overlay = Image.alpha_composite(overlay, chrome_fill)

    # Sleek chrome divider rule with central 4-point star glint
    rule_y = y1 + 18
    rdraw = ImageDraw.Draw(overlay)
    rdraw.line([(width * 0.20, rule_y), (width * 0.80, rule_y)], fill=(120, 240, 255, 210), width=2)
    cx = width // 2
    rdraw.polygon(
        [(cx, rule_y - 12), (cx + 4, rule_y - 3), (cx + 16, rule_y), (cx + 4, rule_y + 3),
         (cx, rule_y + 12), (cx - 4, rule_y + 3), (cx - 16, rule_y), (cx - 4, rule_y - 3)],
        fill=(255, 255, 255, 245),
    )

    # Tracked subtitle cleanly below divider
    spaced_sub = "  ".join(list(subtitle_text))
    s_bbox = rdraw.textbbox((0, 0), spaced_sub, font=sub_font)
    sw = s_bbox[2] - s_bbox[0]
    sx = (width - sw) // 2 - s_bbox[0]
    sy = rule_y + 24 - s_bbox[1]
    rdraw.text((sx, sy + 2), spaced_sub, fill=(10, 5, 30, 210), font=sub_font)
    rdraw.text((sx, sy), spaced_sub, fill=(235, 248, 255, 240), font=sub_font)
    return overlay


def _remove_stride4_grid(im: Image.Image) -> Image.Image:
    """Remove periodic 4px/2px DiT patch-grid artifacts via targeted 2D FFT Gaussian lattice notching."""
    arr = np.asarray(im, dtype=np.float32)
    h, w, c = arr.shape
    cy, cx = h // 2, w // 2
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)

    fy = h / 4.0
    fx = w / 4.0
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    mag = np.log1p(np.abs(np.fft.fftshift(np.fft.fft2(luma))))
    peak = max(float(mag[cy, int(round(cx + fx))]), float(mag[int(round(cy + fy)), cx]))
    floor = float(np.median(mag[cy - 30 : cy + 30, int(round(cx + fx * 0.6)) : int(round(cx + fx * 0.8))]))
    if peak - floor < 2.2:
        return im

    mask = np.ones((h, w), dtype=np.float32)
    for my in (-2, -1, 0, 1, 2):
        for mx in (-2, -1, 0, 1, 2):
            if my == 0 and mx == 0:
                continue
            py = cy + my * fy
            px = cx + mx * fx
            sy = 46.0 if (abs(my) <= 1 and abs(mx) <= 1) else 32.0
            sx = 30.0 if (abs(my) <= 1 and abs(mx) <= 1) else 22.0
            g = np.exp(-0.5 * (((yy - py) / sy) ** 2 + ((xx - px) / sx) ** 2))
            mask *= 1.0 - 0.995 * g

    for my, mx in [(0, 1), (0, -1), (1, 0), (-1, 0)]:
        py = cy + my * (h / 8.0)
        px = cx + mx * (w / 8.0)
        g = np.exp(-0.5 * (((yy - py) / 10.0) ** 2 + ((xx - px) / 7.0) ** 2))
        mask *= 1.0 - 0.85 * g

    out = np.zeros_like(arr)
    for ch in range(c):
        fc = np.fft.fftshift(np.fft.fft2(arr[:, :, ch]))
        out[:, :, ch] = np.real(np.fft.ifft2(np.fft.ifftshift(fc * mask)))
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), mode="RGB")


def _prepare_canvas(img_path: Path) -> np.ndarray:
    """Load scene image, clean any periodic patch grid, upscale smoothly with Lanczos & airbrush polish."""
    im = _remove_stride4_grid(Image.open(img_path).convert("RGB"))
    # Overscan 1.15x of 1080x1920 so Ken Burns motion never shows edges or corner artifacts
    target_w = int(WIDTH * 1.16)
    target_h = int(HEIGHT * 1.16)
    # Center-crop to exact 9:16 first if needed
    src_ratio = im.width / im.height
    dst_ratio = WIDTH / HEIGHT
    if abs(src_ratio - dst_ratio) > 0.005:
        if src_ratio > dst_ratio:
            new_w = int(im.height * dst_ratio)
            left = (im.width - new_w) // 2
            im = im.crop((left, 0, left + new_w, im.height))
        else:
            new_h = int(im.width / dst_ratio)
            top = (im.height - new_h) // 2
            im = im.crop((0, top, im.width, top + new_h))

    # Trim outer 2% border to clean any generative edge flecks before upscaling
    margin_x = max(4, int(im.width * 0.02))
    margin_y = max(4, int(im.height * 0.02))
    im = im.crop((margin_x, margin_y, im.width - margin_x, im.height - margin_y))

    im = im.resize((target_w, target_h), Image.Resampling.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.4, percent=115, threshold=3))
    im = ImageEnhance.Color(im).enhance(1.07)
    im = ImageEnhance.Contrast(im).enhance(1.04)
    return np.asarray(im, dtype=np.uint8)


def _crop_ken_burns(canvas: np.ndarray, scale: float, pan_x: float, pan_y: float) -> np.ndarray:
    """Fast high-quality viewport crop from overscanned canvas."""
    ch, cw, _ = canvas.shape
    crop_w = int(round(cw / scale))
    crop_h = int(round(ch / scale))
    crop_w = min(cw, max(WIDTH // 2, crop_w))
    crop_h = min(ch, max(HEIGHT // 2, crop_h))
    max_dx = (cw - crop_w) / 2.0
    max_dy = (ch - crop_h) / 2.0
    x0 = int(round((cw - crop_w) / 2.0 + pan_x * max_dx * 2.0))
    y0 = int(round((ch - crop_h) / 2.0 + pan_y * max_dy * 2.0))
    x0 = max(0, min(cw - crop_w, x0))
    y0 = max(0, min(ch - crop_h, y0))
    sub = Image.fromarray(canvas[y0 : y0 + crop_h, x0 : x0 + crop_w])
    resized = sub.resize((WIDTH, HEIGHT), Image.Resampling.BILINEAR)
    return np.asarray(resized, dtype=np.uint8)


def _make_sparkle_sprites() -> list[np.ndarray]:
    """Pre-render crisp 4-point airbrushed starlight sparkle sprites in cyan, gold, magenta, white."""
    colors = [
        (140, 248, 255),
        (255, 224, 140),
        (255, 130, 235),
        (255, 255, 255),
    ]
    sprites: list[np.ndarray] = []
    sz = 49
    c = sz // 2
    yy, xx = np.mgrid[0:sz, 0:sz].astype(np.float32) - c
    r = np.sqrt(xx * xx + yy * yy) + 1e-4
    # Soft circular halo + crisp 4-point diffraction spikes
    halo = np.exp(-(r * r) / 26.0) * 0.75
    spike_h = np.exp(-np.abs(yy) * 0.85) * np.exp(-np.abs(xx) * 0.14)
    spike_v = np.exp(-np.abs(xx) * 0.85) * np.exp(-np.abs(yy) * 0.14)
    core = np.exp(-(r * r) / 5.5)
    intensity = np.clip(halo + 0.85 * (spike_h + spike_v) + core, 0.0, 1.0)
    for rgb in colors:
        arr = np.zeros((sz, sz, 3), dtype=np.float32)
        arr[:, :, 0] = intensity * rgb[0] + core * (255 - rgb[0]) * 0.7
        arr[:, :, 1] = intensity * rgb[1] + core * (255 - rgb[1]) * 0.7
        arr[:, :, 2] = intensity * rgb[2] + core * (255 - rgb[2]) * 0.7
        sprites.append(arr)
    return sprites


def _draw_sparkles(
    frame_f: np.ndarray,
    t_local: float,
    stars: np.ndarray,
    sprites: list[np.ndarray],
) -> None:
    """Add drifting twinkling 4-point airbrush stars additively onto float32 frame."""
    sz = sprites[0].shape[0]
    half = sz // 2
    for row in stars:
        x0, y0, vx, vy, phase, speed, amp, c_idx = row
        twinkle = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(phase + t_local * speed))
        alpha = float(amp * twinkle)
        if alpha < 0.08:
            continue
        x = int((x0 + vx * t_local) % WIDTH)
        y = int((y0 + vy * t_local) % HEIGHT)
        x1 = max(0, x - half)
        y1 = max(0, y - half)
        x2 = min(WIDTH, x + half + 1)
        y2 = min(HEIGHT, y + half + 1)
        sx1 = x1 - (x - half)
        sy1 = y1 - (y - half)
        sx2 = sx1 + (x2 - x1)
        sy2 = sy1 + (y2 - y1)
        if x2 > x1 and y2 > y1:
            frame_f[y1:y2, x1:x2] += sprites[int(c_idx)][sy1:sy2, sx1:sx2] * alpha


def _composite_sigil(
    frame_f: np.ndarray,
    sigil_img: Image.Image,
    cx: int,
    cy: int,
    angle_deg: float,
    alpha_scale: float,
) -> None:
    """Additively blend a gently rotating sacred-geometry sigil ring."""
    rot = sigil_img.rotate(angle_deg, resample=Image.Resampling.BILINEAR)
    arr = np.asarray(rot, dtype=np.float32)
    h, w, _ = arr.shape
    x0 = cx - w // 2
    y0 = cy - h // 2
    x1 = max(0, x0)
    y1 = max(0, y0)
    x2 = min(WIDTH, x0 + w)
    y2 = min(HEIGHT, y0 + h)
    if x2 <= x1 or y2 <= y1:
        return
    sx1 = x1 - x0
    sy1 = y1 - y0
    sx2 = sx1 + (x2 - x1)
    sy2 = sy1 + (y2 - y1)
    a = (arr[sy1:sy2, sx1:sx2, 3:4] / 255.0) * alpha_scale
    frame_f[y1:y2, x1:x2] += arr[sy1:sy2, sx1:sx2, :3] * a


def _render_scene_frame(
    scene: SceneSpec,
    canvas: np.ndarray,
    sigil_img: Image.Image | None,
    stars: np.ndarray,
    sprites: list[np.ndarray],
    t_local: float,
    title_arr: np.ndarray | None,
    title_alpha_arr: np.ndarray | None,
) -> np.ndarray:
    u = max(0.0, min(1.0, t_local / SCENE_DURATION_SEC))
    # Smooth ease-in-out curve for gentle cinematic camera glide
    ease = u * u * (3.0 - 2.0 * u)
    s0, s1, px0, py0, px1, py1 = scene.cam
    scale = s0 + (s1 - s0) * ease
    pan_x = px0 + (px1 - px0) * ease
    pan_y = py0 + (py1 - py0) * ease

    frame = _crop_ken_burns(canvas, scale, pan_x, pan_y)
    frame_f = frame.astype(np.float32)

    # Subtle breathing cosmic luminance pulse synced to 80s synth tempo
    breath = 1.0 + 0.025 * math.sin(2.0 * math.pi * 0.4 * t_local)
    frame_f *= breath

    if sigil_img is not None and scene.sigil is not None:
        cx_f, cy_f, _, base_alpha, _ = scene.sigil
        pulse = 0.85 + 0.15 * math.sin(2.0 * math.pi * 0.5 * t_local)
        _composite_sigil(
            frame_f,
            sigil_img,
            int(cx_f * WIDTH),
            int(cy_f * HEIGHT),
            angle_deg=t_local * 9.0,
            alpha_scale=base_alpha * pulse,
        )

    _draw_sparkles(frame_f, t_local, stars, sprites)

    # Crisp 1980s chrome title lockup on Scene 8 (smooth fade-in over first 0.7s of Scene 8)
    if scene.index == 8 and title_arr is not None and title_alpha_arr is not None:
        t_fade = min(1.0, max(0.0, (t_local - 0.35) / 0.75))
        if t_fade > 0.0:
            a = title_alpha_arr * t_fade
            frame_f = frame_f * (1.0 - a) + title_arr * a

    return np.clip(frame_f, 0.0, 255.0).astype(np.uint8)


def render_video(assets_dir: Path, video_out: Path, keyframes_out: Path) -> None:
    """Composite all 8 animated scenes, mux original synth audio, and extract keyframes.jpg."""
    canvases = [_prepare_canvas(assets_dir / f"{sc.slug}.png") for sc in SCENES]
    sigil_imgs = [
        _make_sigil_layer(int(sc.sigil[2] * WIDTH * 2), sc.sigil[4]) if sc.sigil else None
        for sc in SCENES
    ]
    sprites = _make_sparkle_sprites()

    # Deterministic starfield particle table per scene
    star_tables: list[np.ndarray] = []
    for sc in SCENES:
        rng = np.random.default_rng(sc.seed + 99)
        n = sc.star_density
        tbl = np.zeros((n, 8), dtype=np.float32)
        tbl[:, 0] = rng.uniform(0, WIDTH, n)
        tbl[:, 1] = rng.uniform(0, HEIGHT, n)
        tbl[:, 2] = rng.uniform(-14.0, 14.0, n)
        tbl[:, 3] = rng.uniform(-22.0, -4.0, n)
        tbl[:, 4] = rng.uniform(0, 2.0 * math.pi, n)
        tbl[:, 5] = rng.uniform(1.8, 4.5, n)
        tbl[:, 6] = rng.uniform(0.32, 0.78, n)
        tbl[:, 7] = rng.integers(0, len(sprites), n)
        star_tables.append(tbl)

    title_overlay = _make_chrome_title_overlay(WIDTH, HEIGHT)
    title_rgba = np.asarray(title_overlay, dtype=np.float32)
    title_rgb = title_rgba[:, :, :3]
    title_alpha = title_rgba[:, :, 3:4] / 255.0

    with tempfile.TemporaryDirectory(prefix="astral_age_") as tmpdir:
        tmp = Path(tmpdir)
        wav_path = tmp / "soundtrack.wav"
        synthesize_soundtrack(wav_path, duration_sec=TOTAL_DURATION_SEC)

        total_frames = int(round(TOTAL_DURATION_SEC * FPS))
        frames_per_scene = int(round(SCENE_DURATION_SEC * FPS))
        dissolve_frames = int(round(DISSOLVE_SEC * FPS))

        ffmpeg_cmd = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{WIDTH}x{HEIGHT}",
            "-r",
            str(FPS),
            "-i",
            "pipe:0",
            "-i",
            str(wav_path),
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "19",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-b:a",
            "192k",
            "-ar",
            "48000",
            "-movflags",
            "+faststart",
            "-shortest",
            str(video_out),
        ]

        logger.info("Rendering %d frames (%dx%d @ %dfps) -> %s", total_frames, WIDTH, HEIGHT, FPS, video_out)
        t_start = time.time()
        proc = subprocess.Popen(ffmpeg_cmd, stdin=subprocess.PIPE)
        assert proc.stdin is not None

        try:
            for f_idx in range(total_frames):
                s_idx = min(NUM_SCENES - 1, f_idx // frames_per_scene)
                local_f = f_idx - s_idx * frames_per_scene
                t_local = local_f / FPS

                frame_a = _render_scene_frame(
                    SCENES[s_idx],
                    canvases[s_idx],
                    sigil_imgs[s_idx],
                    star_tables[s_idx],
                    sprites,
                    t_local,
                    title_rgb if s_idx == 7 else None,
                    title_alpha if s_idx == 7 else None,
                )

                # Smooth luminous dissolve near end of scenes 0..6
                if s_idx < NUM_SCENES - 1 and local_f >= frames_per_scene - dissolve_frames:
                    p = (local_f - (frames_per_scene - dissolve_frames)) / float(dissolve_frames)
                    next_t = (local_f - (frames_per_scene - dissolve_frames)) / FPS
                    frame_b = _render_scene_frame(
                        SCENES[s_idx + 1],
                        canvases[s_idx + 1],
                        sigil_imgs[s_idx + 1],
                        star_tables[s_idx + 1],
                        sprites,
                        next_t,
                        title_rgb if (s_idx + 1) == 7 else None,
                        title_alpha if (s_idx + 1) == 7 else None,
                    )
                    # Subtle starlight flash peak at dissolve midpoint
                    flash = math.sin(p * math.pi) * 28.0
                    blended = np.clip(
                        frame_a.astype(np.float32) * (1.0 - p) + frame_b.astype(np.float32) * p + flash,
                        0.0,
                        255.0,
                    ).astype(np.uint8)
                    proc.stdin.write(blended.tobytes())
                else:
                    proc.stdin.write(frame_a.tobytes())

                if (f_idx + 1) % 300 == 0:
                    logger.info("  rendered %d/%d frames (%.1fs elapsed)", f_idx + 1, total_frames, time.time() - t_start)
        finally:
            proc.stdin.close()
        rc = proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg encoding failed with exit code {rc}")

    logger.info("Encoded %s (%.2f MiB)", video_out, video_out.stat().st_size / (1024 * 1024))
    extract_keyframes(video_out, keyframes_out)


def extract_keyframes(video_path: Path, keyframes_out: Path) -> None:
    """Extract keyframes.jpg using the EXACT ffprobe/ffmpeg commands from RULES.txt."""
    with tempfile.TemporaryDirectory(prefix="astral_stills_") as tmpdir:
        tmp = Path(tmpdir)
        d_raw = subprocess.check_output(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video_path)],
            text=True,
        ).strip()
        duration = float(d_raw)
        logger.info("Extracting 8 stills from %s (duration=%.3fs)", video_path, duration)
        for i in range(8):
            t_sec = f"{(i + 0.5) * duration / 8.0:.3f}"
            subprocess.check_call(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-y",
                    "-ss",
                    t_sec,
                    "-i",
                    str(video_path),
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=248:441:force_original_aspect_ratio=decrease,pad=248:441:(ow-iw)/2:(oh-ih)/2:black",
                    str(tmp / f"still-{i}.png"),
                ]
            )
        subprocess.check_call(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-i",
                str(tmp / "still-%d.png"),
                "-vf",
                "tile=4x2:padding=4:color=black",
                "-frames:v",
                "1",
                "-q:v",
                "3",
                str(keyframes_out),
            ]
        )
        size = keyframes_out.stat().st_size
        if size > 1_048_576:
            logger.warning("keyframes.jpg exceeded 1 MiB (%d bytes); re-encoding with -q:v 8", size)
            subprocess.check_call(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-y",
                    "-i",
                    str(tmp / "still-%d.png"),
                    "-vf",
                    "tile=4x2:padding=4:color=black",
                    "-frames:v",
                    "1",
                    "-q:v",
                    "8",
                    str(keyframes_out),
                ]
            )
            size = keyframes_out.stat().st_size
        im = Image.open(keyframes_out)
        logger.info("Wrote %s (%dx%d, %d bytes)", keyframes_out, im.width, im.height, size)


def generate_scenes_aihorde(
    scenes_to_gen: list[tuple[SceneSpec, Path]],
    model: str = "Z-Image-Turbo",
    timeout_sec: int = 1200,
) -> None:
    """Submit scenes in parallel to AI Horde (free open-weight Z-Image-Turbo / FLUX.1-Schnell)."""
    if not scenes_to_gen:
        return
    steps = 4 if "Flux" in model else 8
    pending = list(scenes_to_gen)
    active: dict[str, tuple[SceneSpec, Path, str]] = {}

    def submit_one(sc: SceneSpec, out_path: Path, use_model: str) -> str | None:
        st = 4 if "Flux" in use_model else 8
        payload = {
            "prompt": sc.prompt,
            "params": {
                "width": 576,
                "height": 1024,
                "steps": st,
                "cfg_scale": 1.0,
                "sampler_name": "k_euler",
                "n": 1,
                "seed": str(sc.seed),
            },
            "nsfw": False,
            "censor_nsfw": True,
            "models": [use_model],
            "r2": True,
        }
        req = urllib.request.Request(
            f"{AIHORDE_BASE}/generate/async",
            data=json.dumps(payload).encode("utf-8"),
            headers=AIHORDE_HEADERS,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read())
                jid = data["id"]
                logger.info("AI Horde submitted Scene %d (%s, model=%s) -> %s", sc.index, sc.slug, use_model, jid)
                return jid
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", "replace")[:240]
            logger.warning("AI Horde submit Scene %d HTTP %d: %s", sc.index, exc.code, body)
            return None

    t0 = time.time()
    while (pending or active) and (time.time() - t0) < timeout_sec:
        # Fill active queue slots (AI Horde allows concurrent jobs per client)
        while pending and len(active) < 8:
            sc, out_path = pending[0]
            jid = submit_one(sc, out_path, model)
            if jid:
                active[jid] = (sc, out_path, model)
                pending.pop(0)
                time.sleep(1.3)
            else:
                # Likely hit concurrent limit or rate limit; poll active jobs first
                break

        if not active:
            time.sleep(5)
            continue

        time.sleep(10)
        finished_ids: list[str] = []
        for jid, (sc, out_path, use_model) in list(active.items()):
            try:
                chk_req = urllib.request.Request(
                    f"{AIHORDE_BASE}/generate/check/{jid}",
                    headers={"User-Agent": AIHORDE_HEADERS["User-Agent"]},
                )
                st = json.loads(urllib.request.urlopen(chk_req, timeout=20).read())
            except Exception as exc:
                logger.warning("AI Horde check error for Scene %d: %s", sc.index, exc)
                continue

            if st.get("done"):
                res_req = urllib.request.Request(
                    f"{AIHORDE_BASE}/generate/status/{jid}",
                    headers={"User-Agent": AIHORDE_HEADERS["User-Agent"]},
                )
                res = json.loads(urllib.request.urlopen(res_req, timeout=25).read())
                gens = res.get("generations") or []
                if gens and gens[0].get("img"):
                    img_url = gens[0]["img"]
                    raw = urllib.request.urlopen(
                        urllib.request.Request(img_url, headers={"User-Agent": AIHORDE_HEADERS["User-Agent"]}),
                        timeout=45,
                    ).read()
                    im = Image.open(io.BytesIO(raw)).convert("RGB")
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    im.save(out_path, format="PNG")
                    logger.info(
                        "AI Horde SAVED Scene %d -> %s (%dx%d, model=%s, elapsed=%ds)",
                        sc.index,
                        out_path,
                        im.width,
                        im.height,
                        gens[0].get("model"),
                        int(time.time() - t0),
                    )
                    finished_ids.append(jid)
                else:
                    logger.warning("Scene %d done with empty generations; re-queuing", sc.index)
                    finished_ids.append(jid)
                    pending.append((sc, out_path))
            elif st.get("faulted"):
                logger.warning("Scene %d faulted on %s; re-queuing", sc.index, use_model)
                finished_ids.append(jid)
                pending.append((sc, out_path))
            else:
                logger.info(
                    "  [%3ds] Scene %d: q=%s wait=%ss proc=%s",
                    int(time.time() - t0),
                    sc.index,
                    st.get("queue_position"),
                    st.get("wait_time"),
                    st.get("processing"),
                )

        for jid in finished_ids:
            active.pop(jid, None)

    if pending or active:
        raise RuntimeError(f"AI Horde timed out with {len(pending)} pending and {len(active)} active scenes")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Astral Age 60s 80s space magic vertical pilot video.")
    parser.add_argument("--assets-dir", type=Path, default=Path("assets"), help="Directory for generated scene PNGs")
    parser.add_argument("--video-out", type=Path, default=Path("video.mp4"), help="Output MP4 path")
    parser.add_argument("--keyframes-out", type=Path, default=Path("keyframes.jpg"), help="Output keyframes.jpg path")
    parser.add_argument("--backend", choices=["zimg", "flux", "aihorde", "aihorde-flux"], default="aihorde", help="Generative image backend")
    parser.add_argument("--generate-only", action="store_true", help="Only generate missing scene images")
    parser.add_argument("--render-only", action="store_true", help="Skip generation and render from cached scenes")
    parser.add_argument("--regen", type=str, default="", help="Comma-separated scene numbers (1-8) to regenerate")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    regen_set = {int(x.strip()) for x in args.regen.split(",") if x.strip()}
    if not args.render_only:
        args.assets_dir.mkdir(parents=True, exist_ok=True)
        todo = [
            (sc, args.assets_dir / f"{sc.slug}.png")
            for sc in SCENES
            if not (args.assets_dir / f"{sc.slug}.png").exists() or sc.index in regen_set
        ]
        if args.backend == "aihorde":
            generate_scenes_aihorde(todo, model="Z-Image-Turbo")
        elif args.backend == "aihorde-flux":
            generate_scenes_aihorde(todo, model="Flux.1-Schnell fp8 (Compact)")
        else:
            for sc, p in todo:
                generate_scene_image(sc, p, backend=args.backend)

    if not args.generate_only:
        render_video(args.assets_dir, args.video_out, args.keyframes_out)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
