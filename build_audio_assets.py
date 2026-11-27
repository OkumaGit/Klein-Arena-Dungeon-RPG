"""Studio-Pipeline zur Erzeugung nahtloser .ogg (Vorbis) Musik-Stems, Stinger, Ambience & SFX.

Verarbeitet den Referenz-Soundtrack (105.00 BPM, C#-Moll) per Tail-Wrap-Mastering in drei
exakt gleich lange 16-Takt-Stems (je 1.612.800 Samples @ 44.1 kHz Stereo = 36,571429 s)
und synthetisiert mehrschichtige Dark-Synth-/Dungeon-SFX & Umgebungs-Loops im .ogg-Format
(ohne MP3-Encoder-Lücken).
"""

import math
import os
import subprocess
import tempfile
import wave

import imageio_ffmpeg
import numpy as np
import pygame
from scipy import signal

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUDIO_DIR = os.path.join(BASE_DIR, "assets", "audio")
REF_MP3_DEFAULT = (
    r"C:\Users\Student\.gemini\antigravity\brain"
    r"\ccbfff6e-1baa-4c56-8730-a4b93a7fa13f\.user_uploaded\uploaded_media_1795688525937.mp3"
)

SR = 44100
BPM = 105.0
BEAT_S = 60.0 / BPM                 # 0.57142857 s
BAR_S = 4.0 * BEAT_S                # 2.28571429 s
LOOP_BARS = 16
LOOP_SAMPLES = int(round(LOOP_BARS * BAR_S * SR))  # Exakt 1.612.800 Samples!


def encode_ogg(stereo_float, out_path, quality="6"):
    """Speichert ein Stereo-Float-Array (-1..1, Nx2) verlustarm/lückenlos als Ogg Vorbis (.ogg)."""
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    arr = np.asarray(stereo_float, dtype=np.float32)
    if arr.ndim == 1:
        arr = np.column_stack([arr, arr])
    arr = np.clip(arr, -0.985, 0.985)
    pcm16 = (arr * 32767.0).astype(np.int16)

    ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
        tmp_wav = tmp.name
    try:
        with wave.open(tmp_wav, "wb") as wf:
            wf.setnchannels(2)
            wf.setsampwidth(2)
            wf.setframerate(SR)
            wf.writeframes(pcm16.tobytes())
        cmd = [
            ffmpeg_exe,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            tmp_wav,
            "-c:a",
            "libvorbis",
            "-q:a",
            str(quality),
            out_path,
        ]
        subprocess.run(cmd, check=True)
    finally:
        if os.path.exists(tmp_wav):
            os.remove(tmp_wav)


def soft_limit(x, drive=1.0, ceiling=0.94):
    """Sanfter Tanh-Sättigungs-Limiter ohne digitales Clipping."""
    return np.tanh(x * drive) * ceiling


def make_seamless_tail_wrap(pcm, start_sec, n_samples, tail_sec=0.85, xfade_ms=18.0):
    """Schneidet exakt n_samples ab start_sec und legt die natürliche Hallfahne auf den Loop-Anfang."""
    s0 = int(round(start_sec * SR))
    body = pcm[s0:s0 + n_samples].copy()
    if len(body) < n_samples:
        pad = np.zeros((n_samples - len(body), 2), dtype=np.float32)
        body = np.vstack([body, pad])

    # Natürliche Nachhall-Fahne hinter dem Loop-Ende auf den Loop-Start mischen (AAA Tail-Wrap)
    tail_n = min(int(round(tail_sec * SR)), max(0, len(pcm) - (s0 + n_samples)), n_samples // 4)
    if tail_n > 64:
        tail = pcm[s0 + n_samples:s0 + n_samples + tail_n].copy()
        fade_out = (np.cos(np.linspace(0.0, math.pi, tail_n, dtype=np.float32)) * 0.5 + 0.5)[:, None]
        body[:tail_n] += tail * fade_out * 0.72

    # Mikro-Crossfade am exakten Loop-Übergang mit Pre-Roll vor s0 gegen jeglichen Phasen-Klick
    xf_n = min(int(round((xfade_ms / 1000.0) * SR)), s0, 2048)
    if xf_n > 16:
        pre = pcm[s0 - xf_n:s0].copy()
        t_lin = np.linspace(0.0, 1.0, xf_n, dtype=np.float32)[:, None]
        w_out = np.cos(t_lin * math.pi * 0.5)
        w_in = np.sin(t_lin * math.pi * 0.5)
        body[-xf_n:] = body[-xf_n:] * w_out + pre * w_in

    return body


def synth_combat_groove(n_samples, intensity=1.0, boss_mode=False):
    """Erzeugt einen exakt 105-BPM-synchronen Dark-Synth-Drum- & Sub-Bass-Layer in C#-Moll."""
    t = np.arange(n_samples, dtype=np.float32) / SR
    left = np.zeros(n_samples, dtype=np.float32)
    right = np.zeros(n_samples, dtype=np.float32)

    beat_samples = SR * BEAT_S
    total_beats = LOOP_BARS * 4  # 64 Schläge

    # 1) Punchy Sub-Kick auf jedem Viertelschlag (+ Synkopen bei Boss)
    kick_len = int(0.24 * SR)
    kt = np.arange(kick_len, dtype=np.float32) / SR
    k_freq = 50.0 + 115.0 * np.exp(-kt * 34.0)
    k_phase = np.cumsum(2.0 * math.pi * k_freq / SR)
    kick_wave = np.sin(k_phase) * np.exp(-kt * 10.5) + 0.25 * np.sin(k_phase * 2.0) * np.exp(-kt * 28.0)

    # 2) Knackige 16-Bit/Darkwave Gated Snare auf Schlag 2 und 4
    rng = np.random.default_rng(4201)
    sn_len = int(0.19 * SR)
    st = np.arange(sn_len, dtype=np.float32) / SR
    noise = rng.uniform(-1.0, 1.0, sn_len).astype(np.float32)
    b_sn, a_sn = signal.butter(2, [280 / (SR / 2), 4800 / (SR / 2)], btype="band")
    sn_body = np.sin(np.cumsum(2.0 * math.pi * (185.0 + 90.0 * np.exp(-st * 40.0)) / SR)) * np.exp(-st * 22.0)
    snare_wave = 0.65 * signal.lfilter(b_sn, a_sn, noise) * np.exp(-st * 15.0) + 0.45 * sn_body

    # 3) 16tel Cyber-HiHat
    hh_len = int(0.045 * SR)
    ht = np.arange(hh_len, dtype=np.float32) / SR
    b_hh, a_hh = signal.butter(2, 6800 / (SR / 2), btype="high")
    hh_wave = signal.lfilter(b_hh, a_hh, rng.uniform(-1.0, 1.0, hh_len).astype(np.float32)) * np.exp(-ht * 68.0)

    for b_idx in range(total_beats):
        pos = int(round(b_idx * beat_samples))
        # Kick
        end_k = min(n_samples, pos + kick_len)
        seg_k = kick_wave[:end_k - pos] * (0.42 * intensity)
        left[pos:end_k] += seg_k
        right[pos:end_k] += seg_k

        if boss_mode and (b_idx % 4 == 2):
            pos_sub = int(round((b_idx + 0.5) * beat_samples))
            end_ks = min(n_samples, pos_sub + kick_len)
            if pos_sub < n_samples:
                seg_ks = kick_wave[:end_ks - pos_sub] * (0.28 * intensity)
                left[pos_sub:end_ks] += seg_ks
                right[pos_sub:end_ks] += seg_ks

        # Snare auf 2 & 4 (b_idx % 2 == 1)
        if b_idx % 2 == 1:
            end_s = min(n_samples, pos + sn_len)
            seg_s = snare_wave[:end_s - pos] * (0.30 * intensity)
            left[pos:end_s] += seg_s * 0.96
            right[pos:end_s] += seg_s * 1.04

        # 8tel / 16tel Hi-Hats mit leichtem Stereo-Panning
        steps = 4 if boss_mode else 2
        for sub in range(steps):
            h_pos = int(round((b_idx + sub / steps) * beat_samples))
            if h_pos < n_samples:
                end_h = min(n_samples, h_pos + hh_len)
                acc = 0.14 if sub == 0 else (0.19 if sub == steps // 2 else 0.09)
                seg_h = hh_wave[:end_h - h_pos] * (acc * intensity)
                pan_l = 0.82 if sub % 2 == 0 else 1.12
                pan_r = 1.12 if sub % 2 == 0 else 0.82
                left[h_pos:end_h] += seg_h * pan_l
                right[h_pos:end_h] += seg_h * pan_r

    # Dezenter C#1-Sub-Puls (69.30 Hz) im Offbeat für modernen Dark-Synth-Schub
    cs1 = 69.2957
    beat_phase = (t / BEAT_S) % 1.0
    sidechain = np.clip((beat_phase - 0.08) / 0.35, 0.15, 1.0)
    sub_bass = np.sin(2.0 * math.pi * cs1 * t) * 0.16 * intensity * sidechain
    if boss_mode:
        # Leicht angezerrter Oktav-Growl für Valtor
        growl = np.tanh(np.sin(2.0 * math.pi * cs1 * 2.0 * t) * 2.2) * 0.08 * sidechain
        sub_bass += growl

    return np.column_stack([left + sub_bass, right + sub_bass])


def build_music_stems(ref_pcm):
    """Schneidet & mastert die 3 synchronen 16-Takt-Stems (Hub, Combat, Boss) als .ogg."""
    # Stem 1: Ruhe / Katakomben-Hub (9.200s .. 45.771s, warm & atmosphärisch)
    hub = make_seamless_tail_wrap(ref_pcm, start_sec=9.200, n_samples=LOOP_SAMPLES, tail_sec=0.80)
    b_lp, a_lp = signal.butter(2, 9500 / (SR / 2), btype="low")
    hub = signal.lfilter(b_lp, a_lp, hub, axis=0)
    hub = soft_limit(hub * 1.08, drive=1.02, ceiling=0.90)
    encode_ogg(hub, os.path.join(AUDIO_DIR, "music_stem_hub.ogg"), quality="6")

    # Stem 2: Normaler Kampf Räume 1-5 (45.785s .. 82.356s + synchroner Dark-Synth-Groove)
    combat_raw = make_seamless_tail_wrap(ref_pcm, start_sec=45.785, n_samples=LOOP_SAMPLES, tail_sec=0.95)
    combat_drums = synth_combat_groove(LOOP_SAMPLES, intensity=0.88, boss_mode=False)
    combat = soft_limit(combat_raw * 0.92 + combat_drums * 0.72, drive=1.08, ceiling=0.93)
    encode_ogg(combat, os.path.join(AUDIO_DIR, "music_stem_combat.ogg"), quality="6")

    # Stem 3: Bosskampf Raum 6 / Valtor (123.500s .. 160.071s + treibender Boss-Sub & Drums)
    boss_raw = make_seamless_tail_wrap(ref_pcm, start_sec=123.500, n_samples=LOOP_SAMPLES, tail_sec=0.85)
    boss_drums = synth_combat_groove(LOOP_SAMPLES, intensity=1.05, boss_mode=True)
    boss = soft_limit(boss_raw * 0.94 + boss_drums * 0.65, drive=1.12, ceiling=0.95)
    encode_ogg(boss, os.path.join(AUDIO_DIR, "music_stem_boss.ogg"), quality="6")


def _synth_note(freq, dur, sr=SR, bright=0.4, pan=0.0):
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float32) / sr
    env = np.minimum(1.0, t / 0.012) * np.exp(-t * (2.6 / max(0.25, dur)))
    # Warmer Dark-Synth + Chiptune-Obertonmix
    det1 = freq * 1.0035
    det2 = freq * 0.9965
    sig = (
        0.52 * np.sin(2.0 * math.pi * freq * t)
        + 0.24 * signal.sawtooth(2.0 * math.pi * det1 * t) * bright
        + 0.20 * signal.square(2.0 * math.pi * det2 * t) * (bright * 0.55)
        + 0.18 * np.sin(2.0 * math.pi * freq * 2.0 * t)
    ) * env
    l_gain = math.cos((pan + 1.0) * math.pi * 0.25)
    r_gain = math.sin((pan + 1.0) * math.pi * 0.25)
    return np.column_stack([sig * l_gain, sig * r_gain])


def _mix_into(buf, clip, start_s, gain=1.0):
    i0 = max(0, int(round(start_s * SR)))
    i1 = min(len(buf), i0 + len(clip))
    if i1 > i0:
        buf[i0:i1] += clip[:i1 - i0] * gain


def build_stingers(ref_pcm):
    """Erzeugt 4 musikalische Stinger (1.6 - 2.8s) in C#-Moll / Cis-Dur passend zum Soundtrack."""
    # C# minor / major Frequenzen: C#3=138.59, E3=164.81, G#3=207.65, B3=246.94, C#4=277.18, E4=329.63, F4=349.23(E#4), G#4=415.30, C#5=554.37, E5=659.25, G#5=830.61
    # 1) stinger_room_win.ogg (1.85s): Heldenhafter Raumsieg
    dur = 1.85
    buf = np.zeros((int(dur * SR), 2), dtype=np.float32)
    notes = [
        (0.00, 277.18, 0.45, -0.25),
        (0.11, 329.63, 0.45, 0.25),
        (0.22, 415.30, 0.55, -0.15),
        (0.34, 554.37, 1.40, 0.0),
        (0.34, 277.18, 1.40, 0.15),
        (0.34, 138.59, 1.35, 0.0),
    ]
    for st, fr, nd, pn in notes:
        _mix_into(buf, _synth_note(fr, nd, bright=0.55, pan=pn), st, 0.42)
    # Kurzes Harfen-Schimmern aus dem Intro beimischen
    harp_snip = ref_pcm[int(0.12 * SR):int(1.65 * SR)].copy()
    h_env = np.exp(-np.linspace(0.0, 3.2, len(harp_snip), dtype=np.float32))[:, None]
    _mix_into(buf, harp_snip * h_env, 0.0, 0.35)
    encode_ogg(soft_limit(buf, 1.15, 0.92), os.path.join(AUDIO_DIR, "stinger_room_win.ogg"), quality="6")

    # 2) stinger_boss_win.ogg (2.75s): Epischer Boss-Triumph (Picardische Terz auf Cis-Dur!)
    dur = 2.75
    buf = np.zeros((int(dur * SR), 2), dtype=np.float32)
    boss_notes = [
        (0.00, 277.18, 0.38, -0.3),
        (0.14, 329.63, 0.38, 0.3),
        (0.28, 415.30, 0.42, -0.2),
        (0.42, 493.88, 0.42, 0.2),
        (0.58, 554.37, 2.05, 0.0),    # C#5
        (0.58, 698.46, 2.00, 0.25),   # E#5 (Picardy Dur-Strahlen!)
        (0.58, 830.61, 2.05, -0.25),  # G#5
        (0.58, 138.59, 2.05, 0.0),    # C#3 Sub-Fundament
        (0.58, 69.30, 1.90, 0.0),     # C#2 Sub-Boom
    ]
    for st, fr, nd, pn in boss_notes:
        _mix_into(buf, _synth_note(fr, nd, bright=0.68, pan=pn), st, 0.34)
    encode_ogg(soft_limit(buf, 1.2, 0.94), os.path.join(AUDIO_DIR, "stinger_boss_win.ogg"), quality="6")

    # 3) stinger_defeat.ogg (2.35s): Düsterer Katakomben-Abstieg + tiefe Glocke
    dur = 2.35
    buf = np.zeros((int(dur * SR), 2), dtype=np.float32)
    def_notes = [
        (0.00, 329.63, 0.65, -0.2),   # E4
        (0.28, 311.13, 0.65, 0.2),    # D#4
        (0.56, 277.18, 0.75, -0.15),  # C#4
        (0.86, 207.65, 1.40, 0.15),   # G#3
        (0.86, 138.59, 1.45, 0.0),    # C#3
        (0.86, 69.30, 1.45, 0.0),     # C#2
    ]
    for st, fr, nd, pn in def_notes:
        _mix_into(buf, _synth_note(fr, nd, bright=0.28, pan=pn), st, 0.42)
    encode_ogg(soft_limit(buf, 1.1, 0.90), os.path.join(AUDIO_DIR, "stinger_defeat.ogg"), quality="6")

    # 4) stinger_draft_open.ogg (1.60s): Astraler Portal-Schimmer beim Öffnen des 1-aus-3-Beute-Drafts
    dur = 1.60
    buf = np.zeros((int(dur * SR), 2), dtype=np.float32)
    draft_arp = [
        (0.00, 277.18, 1.25, -0.35),
        (0.07, 415.30, 1.20, 0.35),
        (0.14, 554.37, 1.15, -0.20),
        (0.21, 659.25, 1.15, 0.20),
        (0.28, 830.61, 1.15, 0.0),
    ]
    for st, fr, nd, pn in draft_arp:
        _mix_into(buf, _synth_note(fr, nd, bright=0.35, pan=pn), st, 0.34)
    encode_ogg(soft_limit(buf, 1.1, 0.88), os.path.join(AUDIO_DIR, "stinger_draft_open.ogg"), quality="6")


def _loop_crossfade(stereo, xfade_sec=1.0):
    """Macht ein beliebiges Ambience-Array per Equal-Power-Überblendung 100% nahtlos loopbar."""
    xf = int(round(xfade_sec * SR))
    body = stereo[:-xf].copy()
    tail = stereo[-xf:].copy()
    t = np.linspace(0.0, 1.0, xf, dtype=np.float32)[:, None]
    body[:xf] = body[:xf] * np.sin(t * math.pi * 0.5) + tail * np.cos(t * math.pi * 0.5)
    return body


def build_ambience():
    """Erzeugt nahtlose Stereo-.ogg-Umgebungsloops (Katakomben-Fackeln & Smaragd-Wasserkanal)."""
    rng = np.random.default_rng(7711)

    # 1) amb_dungeon_torch.ogg (11s Loop): Tiefer Gewölbe-Raumklang + knisternde Fackeln
    raw_len = int(12.0 * SR)
    t = np.arange(raw_len, dtype=np.float32) / SR
    white_l = rng.normal(0.0, 1.0, raw_len).astype(np.float32)
    white_r = rng.normal(0.0, 1.0, raw_len).astype(np.float32)

    # Sub-Rumpeln des Gewölbes (42..115 Hz)
    b_rum, a_rum = signal.butter(2, [42 / (SR / 2), 115 / (SR / 2)], btype="band")
    rum_l = signal.lfilter(b_rum, a_rum, white_l) * (0.36 + 0.10 * np.sin(2.0 * math.pi * 0.17 * t))
    rum_r = signal.lfilter(b_rum, a_rum, white_r) * (0.36 + 0.10 * np.cos(2.0 * math.pi * 0.19 * t))

    # Sanftes Fackelflammen-Wogen (160..620 Hz)
    b_fl, a_fl = signal.butter(2, [160 / (SR / 2), 620 / (SR / 2)], btype="band")
    fl_mod = 0.55 + 0.45 * np.sin(2.0 * math.pi * 2.3 * t + 0.8 * np.sin(2.0 * math.pi * 0.7 * t))
    fl_l = signal.lfilter(b_fl, a_fl, white_l) * 0.16 * fl_mod
    fl_r = signal.lfilter(b_fl, a_fl, white_r) * 0.16 * fl_mod

    # Organische Holz-/Funken-Knister-Impulse
    crackle_l = np.zeros(raw_len, dtype=np.float32)
    crackle_r = np.zeros(raw_len, dtype=np.float32)
    b_cr, a_cr = signal.butter(2, [1800 / (SR / 2), 7500 / (SR / 2)], btype="band")
    for _ in range(135):
        pos = int(rng.integers(0, raw_len - int(0.04 * SR)))
        clen = int(rng.integers(int(0.004 * SR), int(0.022 * SR)))
        ct = np.arange(clen, dtype=np.float32) / SR
        burst = signal.lfilter(b_cr, a_cr, rng.normal(0.0, 1.0, clen).astype(np.float32)) * np.exp(-ct * 180.0)
        amp = float(rng.uniform(0.05, 0.22))
        pan = float(rng.uniform(0.2, 0.8))
        crackle_l[pos:pos + clen] += burst * amp * pan
        crackle_r[pos:pos + clen] += burst * amp * (1.0 - pan)

    torch_loop = _loop_crossfade(np.column_stack([rum_l + fl_l + crackle_l, rum_r + fl_r + crackle_r]), xfade_sec=1.0)
    encode_ogg(soft_limit(torch_loop * 0.95, 1.0, 0.85), os.path.join(AUDIO_DIR, "amb_dungeon_torch.ogg"), quality="5")

    # 2) amb_canal_water.ogg (10s Loop): Sanftes Plätschern des Smaragd-Wasserkanals + Tropfen
    raw_w = int(11.0 * SR)
    tw = np.arange(raw_w, dtype=np.float32) / SR
    wl = rng.normal(0.0, 1.0, raw_w).astype(np.float32)
    wr = rng.normal(0.0, 1.0, raw_w).astype(np.float32)
    b_w1, a_w1 = signal.butter(2, [340 / (SR / 2), 1450 / (SR / 2)], btype="band")
    b_w2, a_w2 = signal.butter(2, [1500 / (SR / 2), 3800 / (SR / 2)], btype="band")
    mod1 = 0.6 + 0.4 * np.sin(2.0 * math.pi * 0.65 * tw + np.sin(2.0 * math.pi * 0.21 * tw))
    mod2 = 0.5 + 0.5 * np.cos(2.0 * math.pi * 1.15 * tw + 0.7 * np.sin(2.0 * math.pi * 0.37 * tw))
    wat_l = signal.lfilter(b_w1, a_w1, wl) * 0.16 * mod1 + signal.lfilter(b_w2, a_w2, wl) * 0.07 * mod2
    wat_r = signal.lfilter(b_w1, a_w1, wr) * 0.16 * mod2 + signal.lfilter(b_w2, a_w2, wr) * 0.07 * mod1

    # Sanfte Resonanz-Wassertropfen im Kanal
    for _ in range(28):
        pos = int(rng.integers(0, raw_w - int(0.12 * SR)))
        dlen = int(0.09 * SR)
        dt_arr = np.arange(dlen, dtype=np.float32) / SR
        f0 = float(rng.uniform(680.0, 1480.0))
        f_sweep = f0 * (1.0 + 0.55 * (dt_arr / 0.09) ** 0.7)
        drop = np.sin(np.cumsum(2.0 * math.pi * f_sweep / SR)) * np.exp(-dt_arr * 42.0) * float(rng.uniform(0.06, 0.15))
        pan = float(rng.uniform(0.25, 0.75))
        wat_l[pos:pos + dlen] += drop * pan
        wat_r[pos:pos + dlen] += drop * (1.0 - pan)

    water_loop = _loop_crossfade(np.column_stack([wat_l, wat_r]), xfade_sec=1.0)
    encode_ogg(soft_limit(water_loop, 1.0, 0.85), os.path.join(AUDIO_DIR, "amb_canal_water.ogg"), quality="5")


def build_sfx_bank():
    """Erzeugt alle taktischen Kampf- & UI-SFX (inkl. Variationen 1..3) als lückenlose .ogg-Dateien."""
    rng = np.random.default_rng(9001)
    sfx_dir = os.path.join(AUDIO_DIR, "sfx")
    os.makedirs(sfx_dir, exist_ok=True)

    def save_sfx(name, mono_or_stereo):
        encode_ogg(soft_limit(mono_or_stereo, 1.05, 0.94), os.path.join(sfx_dir, f"{name}.ogg"), quality="6")

    # --- UI & MENÜS ---
    # 1) ui_hover: feiner Glas-/Mechanik-Mikrotick (24 ms)
    t = np.arange(int(0.024 * SR), dtype=np.float32) / SR
    hov = (0.55 * np.sin(2 * math.pi * 1680.0 * t) + 0.35 * np.sin(2 * math.pi * 3120.0 * t)) * np.exp(-t * 175.0)
    save_sfx("ui_hover", hov * 0.48)

    # 2) ui_click: tiefer taktiler Schiefer-/Mechanik-Klick (55 ms)
    t = np.arange(int(0.055 * SR), dtype=np.float32) / SR
    clk_f = 420.0 * np.exp(-t * 38.0) + 145.0
    clk = 0.65 * np.sin(np.cumsum(2 * math.pi * clk_f / SR)) * np.exp(-t * 58.0)
    clk += 0.30 * np.sin(2 * math.pi * 1120.0 * t) * np.exp(-t * 140.0)
    save_sfx("ui_click", clk * 0.72)

    # 3) card_locked: mechanischer Riegel + dumpfer Cooldown-Puls
    t = np.arange(int(0.19 * SR), dtype=np.float32) / SR
    gate = np.where((t >= 0.072) & (t <= 0.090), 0.08, 1.0).astype(np.float32)
    f_lk = np.where(t < 0.08, 185.0, 132.0)
    lck = (0.55 * np.tanh(np.sin(np.cumsum(2 * math.pi * f_lk / SR)) * 2.5) + 0.35 * np.sin(2 * math.pi * 92.0 * t)) * np.exp(-t * 11.0) * gate
    save_sfx("card_locked", lck * 0.78)

    # 4) shop_coins: echter Münzen-Klang (mehrere hochfrequente Gold-Scheiben-Impulse)
    dur = 0.42
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    for delay, f_base in ((0.00, 2640.0), (0.055, 3180.0), (0.115, 2890.0), (0.165, 3620.0)):
        i0 = int(delay * SR)
        cl = int(0.22 * SR)
        ct = np.arange(cl, dtype=np.float32) / SR
        ring = (
            0.52 * np.sin(2 * math.pi * f_base * ct)
            + 0.34 * np.sin(2 * math.pi * (f_base * 1.414) * ct)
            + 0.22 * np.sin(2 * math.pi * (f_base * 2.13) * ct)
        ) * np.exp(-ct * 19.0)
        end = min(len(buf), i0 + cl)
        buf[i0:end] += ring[:end - i0] * 0.48
    save_sfx("shop_coins", buf)

    # 5) equip_armor_1..2: metallisches Anlegen (Platten-Verschluss + Lederriemen)
    for v in (1, 2):
        dur = 0.28
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        n_leather = rng.normal(0.0, 1.0, len(t)).astype(np.float32)
        b_l, a_l = signal.butter(2, [300 / (SR / 2), 1600 / (SR / 2)], btype="band")
        strap = signal.lfilter(b_l, a_l, n_leather) * np.exp(-t * 22.0) * 0.45
        f_clank = 520.0 if v == 1 else 465.0
        clank_t = np.maximum(0.0, t - 0.045)
        clank_on = (t >= 0.045).astype(np.float32)
        clank = (
            0.50 * np.sin(2 * math.pi * f_clank * clank_t)
            + 0.35 * np.sin(2 * math.pi * (f_clank * 1.73) * clank_t)
            + 0.25 * np.sin(2 * math.pi * 165.0 * clank_t)
        ) * np.exp(-clank_t * 18.0) * clank_on
        save_sfx(f"equip_armor_{v}", strap + clank * 0.72)

    # 6) altar_upgrade: kristalliner Runen-Resonanz-Akkord + Sub-Welle
    dur = 0.68
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    freqs = (277.18, 415.30, 554.37, 830.61, 1108.73)
    alt = np.zeros_like(t)
    for idx_f, fr in enumerate(freqs):
        st_off = idx_f * 0.045
        lt = np.maximum(0.0, t - st_off)
        mask = (t >= st_off).astype(np.float32)
        alt += 0.26 * mask * np.sin(2 * math.pi * fr * lt * (1.0 + 0.003 * np.sin(2 * math.pi * 7.0 * lt))) * np.exp(-lt * 4.2)
    alt += 0.30 * np.sin(2 * math.pi * 138.59 * t) * np.exp(-t * 5.0)
    save_sfx("altar_upgrade", alt)

    # 7) step_stone_1..3: gedämpfte Stiefelschritte auf Katakomben-Steinplatten
    for v in range(1, 4):
        t = np.arange(int(0.085 * SR), dtype=np.float32) / SR
        nz = rng.normal(0.0, 1.0, len(t)).astype(np.float32)
        b_st, a_st = signal.butter(2, [(140 + v * 25) / (SR / 2), (920 + v * 90) / (SR / 2)], btype="band")
        thud = 0.45 * np.sin(np.cumsum(2 * math.pi * (125.0 * np.exp(-t * 36.0) + 52.0) / SR)) * np.exp(-t * 42.0)
        grit = 0.40 * signal.lfilter(b_st, a_st, nz) * np.exp(-t * 50.0)
        save_sfx(f"step_stone_{v}", (thud + grit) * 0.65)

    # --- KAMPF: AUSHOL-SWOOSHES (VOR DEM HIT-STOP!) ---
    # sword_whoosh (75 ms Luftschneiden)
    t = np.arange(int(0.085 * SR), dtype=np.float32) / SR
    nz = rng.normal(0.0, 1.0, len(t)).astype(np.float32)
    b_sw, a_sw = signal.butter(2, [700 / (SR / 2), 4200 / (SR / 2)], btype="band")
    env_w = np.maximum(0.0, np.sin(np.pi * (t / t[-1]))) ** 1.4
    wh_sw = signal.lfilter(b_sw, a_sw, nz) * env_w * 0.72 + 0.22 * np.sin(np.cumsum(2 * math.pi * np.linspace(1350, 420, len(t)) / SR)) * env_w
    save_sfx("sword_whoosh", wh_sw)

    # shield_whoosh (80 ms schweres Schild-Stemmen)
    b_sh, a_sh = signal.butter(2, [180 / (SR / 2), 1200 / (SR / 2)], btype="band")
    wh_sh = signal.lfilter(b_sh, a_sh, nz) * env_w * 0.58 + 0.35 * np.sin(np.cumsum(2 * math.pi * np.linspace(260, 130, len(t)) / SR)) * env_w
    save_sfx("shield_whoosh", wh_sh)

    # magic_whoosh (85 ms Plasma-Aufladung)
    wh_mg = 0.42 * np.sin(np.cumsum(2 * math.pi * np.linspace(320, 1280, len(t)) / SR)) * env_w
    wh_mg += 0.30 * signal.lfilter(b_sw, a_sw, rng.normal(0.0, 1.0, len(t)).astype(np.float32)) * env_w
    save_sfx("magic_whoosh", wh_mg)

    # --- KAMPF: GESCHICHTETE TREFFER-IMPACTS (EXAKT AUF HIT-STOP-KONTAKT!) ---
    # 1) sword_hit_1..3: Stahl-Klingenklang + Crunch + 50Hz Sub-Bass-Punch
    for v in range(1, 4):
        dur = 0.29
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        p_mult = 0.95 + 0.05 * v
        sub = 0.62 * np.sin(np.cumsum(2 * math.pi * (165.0 * np.exp(-t * 32.0) + 48.0) / SR)) * np.exp(-t * 13.0)
        steel = (
            0.34 * np.sin(2 * math.pi * 920.0 * p_mult * t)
            + 0.26 * np.sin(2 * math.pi * 1790.0 * p_mult * t)
            + 0.18 * np.sin(2 * math.pi * 2840.0 * p_mult * t)
        ) * np.exp(-t * 16.5)
        b_cr, a_cr = signal.butter(2, [500 / (SR / 2), 5200 / (SR / 2)], btype="band")
        crunch = 0.45 * signal.lfilter(b_cr, a_cr, rng.normal(0.0, 1.0, len(t)).astype(np.float32)) * np.exp(-t * 34.0)
        save_sfx(f"sword_hit_{v}", sub + steel + crunch)

    # 2) shield_block_1..3: Dumpfer Metall-Aufprall + Turmschild-Glocke + Neon-Rüstungs-Auflade-Summen
    for v in range(1, 4):
        dur = 0.36
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        p_mult = 0.96 + 0.04 * v
        thud = 0.60 * np.sin(np.cumsum(2 * math.pi * (150.0 * np.exp(-t * 28.0) + 54.0) / SR)) * np.exp(-t * 15.0)
        clang = (
            0.38 * np.sin(2 * math.pi * 415.3 * p_mult * t)
            + 0.28 * np.sin(2 * math.pi * 622.2 * p_mult * t)
            + 0.18 * np.sin(2 * math.pi * 1080.0 * p_mult * t)
        ) * np.exp(-t * 10.5)
        # Neon-Auflade-Gleitton für die blaue Rüstungsleiste
        charge_f = np.linspace(240.0, 560.0 * p_mult, len(t))
        charge = 0.24 * np.sin(np.cumsum(2 * math.pi * charge_f / SR)) * np.sin(np.pi * np.minimum(1.0, t / dur)) * np.exp(-t * 3.2)
        save_sfx(f"shield_block_{v}", thud + clang + charge)

    # 3) magic_cast_1..3: Plasma-Knistern + arkaner Energie-Ausbruch + Sub-Drop
    for v in range(1, 4):
        dur = 0.38
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        p_mult = 0.95 + 0.05 * v
        sub_drop = 0.50 * np.sin(np.cumsum(2 * math.pi * np.linspace(140.0, 46.0, len(t)) / SR)) * np.exp(-t * 9.5)
        arc_f = (360.0 + 480.0 * np.exp(-t * 14.0)) * p_mult
        plasma = 0.42 * np.tanh(np.sin(np.cumsum(2 * math.pi * arc_f / SR)) * 2.2) * np.exp(-t * 8.5)
        shimmer = 0.28 * np.sin(2 * math.pi * 1108.7 * p_mult * t * (1.0 + 0.02 * np.sin(2 * math.pi * 24.0 * t))) * np.exp(-t * 7.0)
        b_zp, a_zp = signal.butter(2, 2400 / (SR / 2), btype="high")
        zap = 0.34 * signal.lfilter(b_zp, a_zp, rng.normal(0.0, 1.0, len(t)).astype(np.float32)) * np.exp(-t * 26.0)
        save_sfx(f"magic_cast_{v}", sub_drop + plasma + shimmer + zap)

    # 4) armor_break: Kristallin-metallisches Zerbersten des Rüstungs-Schilds!
    dur = 0.48
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    shatter = np.zeros_like(t)
    for delay, fr in ((0.00, 1420.0), (0.025, 2180.0), (0.055, 1760.0), (0.085, 2890.0), (0.12, 1240.0)):
        i0 = int(delay * SR)
        sl = len(t) - i0
        st_a = np.arange(sl, dtype=np.float32) / SR
        shatter[i0:] += 0.28 * np.sin(2 * math.pi * fr * st_a) * np.exp(-st_a * 14.0)
    b_gl, a_gl = signal.butter(2, [1800 / (SR / 2), 8500 / (SR / 2)], btype="band")
    burst_g = 0.55 * signal.lfilter(b_gl, a_gl, rng.normal(0.0, 1.0, len(t)).astype(np.float32)) * np.exp(-t * 16.0)
    boom = 0.52 * np.sin(np.cumsum(2 * math.pi * np.linspace(180.0, 48.0, len(t)) / SR)) * np.exp(-t * 11.0)
    save_sfx("armor_break", shatter + burst_g + boom)

    # 5) clash_tie: Funkensprühendes Parieren bei Unentschieden
    dur = 0.26
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    parry = (
        0.44 * np.sin(2 * math.pi * 1180.0 * t)
        + 0.36 * np.sin(2 * math.pi * 1940.0 * t)
        + 0.32 * np.sin(np.cumsum(2 * math.pi * np.linspace(280.0, 110.0, len(t)) / SR))
    ) * np.exp(-t * 15.0)
    save_sfx("clash_tie", parry)

    # 6) enemy_hit_1..2: Dumpfer Gegentreffer auf Helden-Rüstung/HP
    for v in (1, 2):
        dur = 0.25
        t = np.arange(int(dur * SR), dtype=np.float32) / SR
        f0 = 205.0 if v == 1 else 182.0
        eh = 0.65 * np.sin(np.cumsum(2 * math.pi * (f0 * np.exp(-t * 22.0) + 44.0) / SR)) * np.exp(-t * 14.0)
        b_ec, a_ec = signal.butter(2, [220 / (SR / 2), 2600 / (SR / 2)], btype="band")
        eh += 0.42 * signal.lfilter(b_ec, a_ec, rng.normal(0.0, 1.0, len(t)).astype(np.float32)) * np.exp(-t * 24.0)
        save_sfx(f"enemy_hit_{v}", eh)

    # 7) potion_drink: Perlender Heil- & Rüstungs-Trank
    dur = 0.42
    buf = np.zeros(int(dur * SR), dtype=np.float32)
    for st_s, fr in ((0.00, 415.30), (0.065, 554.37), (0.13, 659.25), (0.195, 830.61)):
        i0 = int(st_s * SR)
        nl = int(0.18 * SR)
        nt = np.arange(nl, dtype=np.float32) / SR
        end = min(len(buf), i0 + nl)
        tone = (0.55 * np.sin(2 * math.pi * fr * nt) + 0.28 * np.sin(2 * math.pi * fr * 2 * nt)) * np.exp(-nt * 12.0)
        buf[i0:end] += tone[:end - i0] * 0.46
    save_sfx("potion_drink", buf)

    # --- BEUTE-DRAFT (80 ms KARTEN-WHOOSHES, HOVER-HUM, CONFIRM-CHORD) ---
    for v, f_center in ((1, 950.0), (2, 1180.0), (3, 1420.0)):
        t = np.arange(int(0.11 * SR), dtype=np.float32) / SR
        b_cd, a_cd = signal.butter(2, [max(180.0, f_center * 0.45) / (SR / 2), min(7500.0, f_center * 2.2) / (SR / 2)], btype="band")
        env_c = np.maximum(0.0, np.sin(np.pi * (t / t[-1]))) ** 1.3
        cd_w = signal.lfilter(b_cd, a_cd, rng.normal(0.0, 1.0, len(t)).astype(np.float32)) * env_c * 0.65
        cd_w += 0.22 * np.sin(2 * math.pi * f_center * 0.5 * t) * env_c
        save_sfx(f"card_deal_{v}", cd_w)

    # loot_hover: Sanftes magnetisches Summen beim Überfahren einer Beutekarte
    t = np.arange(int(0.14 * SR), dtype=np.float32) / SR
    lh = (0.45 * np.sin(2 * math.pi * 277.18 * t) + 0.30 * np.sin(2 * math.pi * 554.37 * t)) * np.sin(np.pi * (t / t[-1])) * 0.45
    save_sfx("loot_hover", lh)

    # loot_confirm: Kraftvoller Bestätigungs-Akkord bei Wahl einer Run-Karte
    dur = 0.62
    t = np.arange(int(dur * SR), dtype=np.float32) / SR
    lc = (
        0.34 * np.sin(2 * math.pi * 277.18 * t)
        + 0.30 * np.sin(2 * math.pi * 415.30 * t)
        + 0.28 * np.sin(2 * math.pi * 554.37 * t)
        + 0.22 * np.sin(2 * math.pi * 830.61 * t)
    ) * np.minimum(1.0, t / 0.01) * np.exp(-t * 4.5)
    save_sfx("loot_confirm", lc)


def main(ref_mp3=REF_MP3_DEFAULT):
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    if not pygame.mixer.get_init():
        pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=1024)

    if not os.path.isfile(ref_mp3):
        raise FileNotFoundError(f"Referenz-Audiodatei nicht gefunden: {ref_mp3}")

    snd = pygame.mixer.Sound(ref_mp3)
    ref_pcm = np.frombuffer(snd.get_raw(), dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32768.0

    build_music_stems(ref_pcm)
    build_stingers(ref_pcm)
    build_ambience()
    build_sfx_bank()

    # Verifikation: Alle 3 Stems müssen als .ogg geladen exakt identische Sample-Länge besitzen!
    s_hub = len(pygame.mixer.Sound(os.path.join(AUDIO_DIR, "music_stem_hub.ogg")).get_raw())
    s_com = len(pygame.mixer.Sound(os.path.join(AUDIO_DIR, "music_stem_combat.ogg")).get_raw())
    s_bos = len(pygame.mixer.Sound(os.path.join(AUDIO_DIR, "music_stem_boss.ogg")).get_raw())
    assert s_hub == s_com == s_bos, f"Stem length mismatch: {s_hub}, {s_com}, {s_bos}"

    ogg_count = 0
    total_bytes = 0
    for root, _, files in os.walk(AUDIO_DIR):
        for fn in files:
            if fn.endswith(".ogg"):
                ogg_count += 1
                total_bytes += os.path.getsize(os.path.join(root, fn))
    print(
        f"Audio-Build komplett: {ogg_count} .ogg-Dateien ({total_bytes / (1024 * 1024):.2f} MB), "
        f"exakte Stem-Bytes={s_hub} ({s_hub // 4} Stereo-Frames = {s_hub / (4 * SR):.6f}s @ 105.00 BPM)!"
    )


if __name__ == "__main__":
    main()
