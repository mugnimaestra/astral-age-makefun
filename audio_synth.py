"""Original 1980s New Age space-magic synthesizer soundtrack generator (pure NumPy)."""

from __future__ import annotations

import logging
import math
import wave
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)

SAMPLE_RATE = 48000
DURATION_SEC = 60.0


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def _soft_saw_pad(t: np.ndarray, freq: float, detune_cents: float = 7.0) -> tuple[np.ndarray, np.ndarray]:
    """Warm 1980s Juno/Prophet-style detuned pad with harmonic rolloff."""
    ratios = [
        2.0 ** (-detune_cents / 1200.0),
        1.0,
        2.0 ** (detune_cents / 1200.0),
        2.0 ** (detune_cents * 1.6 / 1200.0),
    ]
    left = np.zeros_like(t)
    right = np.zeros_like(t)
    for idx, r in enumerate(ratios):
        f = freq * r
        phase = 2.0 * np.pi * f * t
        # Band-limited warm saw/triangle blend (harmonics 1..5)
        sig = (
            1.00 * np.sin(phase)
            + 0.42 * np.sin(2.0 * phase)
            + 0.22 * np.sin(3.0 * phase)
            + 0.11 * np.sin(4.0 * phase)
            + 0.05 * np.sin(5.0 * phase)
        )
        pan = 0.25 + 0.5 * (idx / (len(ratios) - 1))
        left += sig * math.cos(pan * math.pi * 0.5)
        right += sig * math.sin(pan * math.pi * 0.5)
    return left * 0.24, right * 0.24


def _fm_crystal_bell(t_local: np.ndarray, freq: float, amp: float = 0.16) -> np.ndarray:
    """DX7-inspired crystalline bell tone with metallic inharmonic shimmer."""
    env = np.exp(-t_local * 2.1) * (1.0 - np.exp(-t_local * 140.0))
    mod_env = np.exp(-t_local * 4.5)
    mod = 2.6 * mod_env * np.sin(2.0 * np.pi * (freq * 3.5) * t_local)
    carrier = np.sin(2.0 * np.pi * freq * t_local + mod)
    shimmer = 0.28 * np.exp(-t_local * 3.4) * np.sin(2.0 * np.pi * (freq * 2.0) * t_local)
    return amp * env * (carrier + shimmer)


def _apply_stereo_delay(
    left: np.ndarray,
    right: np.ndarray,
    sr: int = SAMPLE_RATE,
    delay_l: float = 0.375,
    delay_r: float = 0.500,
    feedback: float = 0.42,
    wet: float = 0.34,
) -> tuple[np.ndarray, np.ndarray]:
    """Ping-pong cosmic delay/reverb tail."""
    dl = int(delay_l * sr)
    dr = int(delay_r * sr)
    out_l = left.copy()
    out_r = right.copy()
    tap_l = left.copy()
    tap_r = right.copy()
    gain = wet
    for _ in range(5):
        shifted_l = np.zeros_like(left)
        shifted_r = np.zeros_like(right)
        if dl < len(left):
            shifted_l[dl:] = tap_r[:-dl]
        if dr < len(right):
            shifted_r[dr:] = tap_l[:-dr]
        out_l += shifted_l * gain
        out_r += shifted_r * gain
        tap_l = shifted_l
        tap_r = shifted_r
        gain *= feedback
    return out_l, out_r


def synthesize_soundtrack(output_wav: Path, duration_sec: float = DURATION_SEC) -> Path:
    """Synthesize a 60-second original 80s New Age space-magic synth soundtrack."""
    n_samples = int(SAMPLE_RATE * duration_sec)
    t = np.linspace(0.0, duration_sec, n_samples, endpoint=False, dtype=np.float64)
    left = np.zeros(n_samples, dtype=np.float64)
    right = np.zeros(n_samples, dtype=np.float64)

    # 8 scenes x 7.5 seconds = 60.0s; emotional D-Lydian / B-minor space-opera progression
    # Each scene: (bass_midi, chord_midis, intensity, arp_notes)
    scenes = [
        # 1. Opening Hook: Mysterious wonder (Dmaj9#11)
        (38, [50, 57, 61, 66, 68], 0.80, [62, 66, 69, 73, 76, 78]),
        # 2. Floating Crystal Citadel: Expansive awe (Bm9)
        (35, [47, 54, 57, 61, 66], 0.82, [59, 62, 66, 69, 73, 78]),
        # 3. Awakening Star-Familiar: Shimmering spell (Gmaj7#11)
        (43, [55, 59, 62, 66, 73], 0.88, [67, 71, 74, 78, 81, 85]),
        # 4. Chrome Solar Skiff Voyage: Soaring momentum (Aadd9)
        (45, [52, 57, 61, 64, 71], 0.90, [64, 69, 73, 76, 81, 83]),
        # 5. Obsidian Eclipse Archon: Dark tension (F#m9)
        (42, [54, 57, 61, 64, 68], 0.95, [61, 64, 68, 71, 73, 76]),
        # 6. Astral Beam Duel: Driving climax (Em9 -> G/A)
        (40, [52, 55, 59, 62, 66], 1.00, [64, 67, 71, 74, 78, 83]),
        # 7. Seventh Prism Stargate: Transcendent bloom (Bmaj7/A -> Gmaj9)
        (43, [55, 59, 62, 66, 71], 0.96, [67, 71, 74, 78, 83, 86]),
        # 8. Into the Astral Age Finale: Heroic resolution (Dmaj9#11)
        (38, [50, 57, 62, 66, 69, 73], 0.92, [62, 66, 69, 73, 78, 81]),
    ]

    scene_len = duration_sec / len(scenes)
    rng = np.random.default_rng(1984)

    for s_idx, (bass_midi, chord, intensity, arp) in enumerate(scenes):
        start_sec = s_idx * scene_len
        end_sec = (s_idx + 1) * scene_len
        i0 = int(start_sec * SAMPLE_RATE)
        i1 = min(n_samples, int(end_sec * SAMPLE_RATE))
        ts = t[i0:i1] - start_sec
        seg_len = i1 - i0

        # Smooth crossfade window for lush pad Continuity
        fade = int(0.85 * SAMPLE_RATE)
        env = np.ones(seg_len, dtype=np.float64)
        if fade < seg_len // 2:
            env[:fade] = 0.5 - 0.5 * np.cos(np.linspace(0.0, np.pi, fade))
            env[-fade:] = 0.5 + 0.5 * np.cos(np.linspace(0.0, np.pi, fade))

        # Slow analog filter-like LFO shimmer
        lfo = 0.78 + 0.22 * np.sin(2.0 * np.pi * 0.22 * ts + s_idx * 0.7)

        # Warm Juno/Prophet chord pads
        pad_l = np.zeros(seg_len, dtype=np.float64)
        pad_r = np.zeros(seg_len, dtype=np.float64)
        for m in chord:
            pl, pr = _soft_saw_pad(ts, midi_to_hz(m), detune_cents=8.0)
            pad_l += pl
            pad_r += pr
        pad_scale = (0.34 / max(1, len(chord) ** 0.5)) * intensity
        left[i0:i1] += pad_l * env * lfo * pad_scale
        right[i0:i1] += pad_r * env * lfo * pad_scale

        # Sub-octave Moog analog bass with rhythmic pulse during scenes 4-6
        bass_hz = midi_to_hz(bass_midi)
        pulse_rate = 2.0 if s_idx in (3, 4, 5) else 0.5
        bass_pulse = 0.72 + 0.28 * np.sin(2.0 * np.pi * pulse_rate * ts)
        bass = (
            0.75 * np.sin(2.0 * np.pi * bass_hz * ts)
            + 0.30 * np.sin(2.0 * np.pi * bass_hz * 2.0 * ts)
            + 0.12 * np.sin(2.0 * np.pi * bass_hz * 3.0 * ts)
        ) * bass_pulse * env * 0.26 * intensity
        left[i0:i1] += bass
        right[i0:i1] += bass

        # Sparkling DX7 crystal bell arpeggio (16th/8th starlight sequence)
        step_sec = 0.3125 if s_idx in (4, 5) else 0.375
        n_steps = int(scene_len / step_sec)
        for k in range(n_steps):
            note_start = i0 + int(k * step_sec * SAMPLE_RATE)
            note_dur = min(int(1.6 * SAMPLE_RATE), n_samples - note_start)
            if note_dur <= 100:
                continue
            t_loc = np.arange(note_dur, dtype=np.float64) / SAMPLE_RATE
            midi_note = arp[k % len(arp)] + (12 if (k % 7 == 5) else 0)
            bell = _fm_crystal_bell(t_loc, midi_to_hz(midi_note), amp=0.11 * intensity)
            pan = 0.2 + 0.6 * ((k % 4) / 3.0)
            left[note_start : note_start + note_dur] += bell * math.cos(pan * math.pi * 0.5)
            right[note_start : note_start + note_dur] += bell * math.sin(pan * math.pi * 0.5)

        # Cosmic stardust whoosh swell on scene entry
        whoosh_len = min(int(1.4 * SAMPLE_RATE), seg_len)
        noise = rng.standard_normal(whoosh_len)
        # Smooth noise via moving average to make silky cosmic wind
        kernel = np.ones(64) / 64.0
        silky = np.convolve(noise, kernel, mode="same")
        w_env = np.sin(np.linspace(0.0, np.pi, whoosh_len)) ** 2 * 0.10
        left[i0 : i0 + whoosh_len] += silky * w_env
        right[i0 : i0 + whoosh_len] += silky[::-1] * w_env

    # Cosmic stereo ping-pong delay
    left, right = _apply_stereo_delay(left, right)

    # Gentle master fade-in (0.3s) and fade-out (1.2s)
    fi = int(0.3 * SAMPLE_RATE)
    fo = int(1.2 * SAMPLE_RATE)
    left[:fi] *= np.linspace(0.0, 1.0, fi)
    right[:fi] *= np.linspace(0.0, 1.0, fi)
    left[-fo:] *= np.linspace(1.0, 0.0, fo)
    right[-fo:] *= np.linspace(1.0, 0.0, fo)

    # Soft tanh saturation + normalize to -1.5 dBFS
    left = np.tanh(left * 1.15)
    right = np.tanh(right * 1.15)
    peak = max(float(np.max(np.abs(left))), float(np.max(np.abs(right))), 1e-6)
    scale = 0.84 / peak
    stereo = np.stack([left * scale, right * scale], axis=1)
    pcm = np.clip(stereo * 32767.0, -32768, 32767).astype(np.int16)

    output_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(output_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(pcm.tobytes())

    logger.info("Wrote synthesized 80s New Age soundtrack to %s (%d samples)", output_wav, n_samples)
    return output_wav


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    synthesize_soundtrack(Path("soundtrack.wav"))
