"""Join several clips into one story with b-roll: story.py work/<name>/edit.json [--draft | --plan]   (--plan only prints when each word lands)

edit.json:
  name      finished/<name>.mp4
  look      extra ffmpeg colour filter for the talking shots (optional)
  hook      [text, seconds, pixels to move it down]
  segments  [{clip, keep: "0-11,14" (leave out to keep everything), fix: {"30": "this"}, hold: {"15": 0.9}}]   hold keeps extra silence after a word   word numbers from work/<clip>/transcript.txt
  broll     [{from: [segment, word], to: [segment, word], src, start, crop: "w:h:x:y", fit: "cover"|"panel", scroll: pixels}]
            or {from, until, draw: "stage", args: [...]} for an animated screen from screens.py
  sounds    true adds quiet pops and whooshes; any b-roll or pop can name its own: sound: "boom" (see sounds.py), "" for none
            a pop can be round profile pictures instead: faces: [[picture, name, line], ...]
  music     {src, start, gain, stop: [segment, word], back: [segment, word]}   stop goes silent for a joke, back returns
  pops      [{from, to, emoji, say, look, count}]             pop-up cards above the head, see pops.py
"from" is when that word starts, "to" is when that word ends; b-roll can use "until" (when a word starts) instead. src is relative to edit.json. Raw clips are never changed.
"""
import hashlib, json, subprocess, sys, wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import pops
import reel
import screens
import sounds
from reel import FPS, SR, ROOT, run

path = Path(sys.argv[1]).resolve()
draft = "--draft" in sys.argv
edit, d = json.loads(path.read_text(encoding="utf-8")), path.parent
HDR = "zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:param=0.6:desat=0,zscale=t=bt709:m=bt709:r=tv,"
ENC = ["-c:v", "libx264", "-preset", "ultrafast" if draft else "veryfast"]

# Work out which frames of every clip stay, and where each kept word lands in the finished video.
shots, when, words_out, parts, base = [], {}, [], [], 0
step, fade = SR // FPS, np.linspace(0, 1, SR // 200, dtype=np.float32)
for si, seg in enumerate(edit["segments"]):
    clip = next(p for p in (ROOT / "footage").iterdir() if p.stem == seg["clip"])
    words = json.loads((ROOT / "work" / clip.stem / "words.json").read_text(encoding="utf-8"))
    keep, audio = reel.ranges(seg["keep"]) if "keep" in seg else set(range(len(words))), reel.load_audio(clip)
    for k, v in seg.get("fix", {}).items():
        words[int(k)]["w"] = v
    spans = reel.plan(audio, words, set(range(len(words))) - keep)
    for k, extra in seg.get("hold", {}).items():
        mid = (words[int(k)]["s"] + words[int(k)]["e"]) / 2 * FPS
        n = next(i for i, (a, b) in enumerate(spans) if a <= mid < b)
        spans[n][1] = min(spans[n][1] + round(extra * FPS), spans[n + 1][0] if n + 1 < len(spans) else len(audio) * FPS // SR)
    for a, b in spans:
        starts = []
        for i in sorted(keep):
            w = words[i]
            if a <= (w["s"] + w["e"]) / 2 * FPS < b:
                s, e = base + max(w["s"] * FPS, a) - a, base + min(w["e"] * FPS, b) - a
                when[si, i] = (s, e)
                starts.append(round(s - base))
                words_out.append(dict(w=w["w"], s=s / FPS, e=e / FPS))
        p, src = np.zeros((b - a) * step, np.float32), audio[a * step:b * step]
        p[:len(src)] = src
        p[:len(fade)] *= fade; p[-len(fade):] *= fade[::-1]
        parts.append(p)
        # Shots over 1.8 s also get a quick punch-in, on the word closest to their middle.
        punch = min(starts, key=lambda x: abs(x - (b - a) / 2)) if starts and b - a > 1.8 * FPS else None
        shots.append((clip, a, b, punch))
        base += b - a
    lost = [i for i in keep if (si, i) not in when]
    if lost:
        print(f"warning: {clip.stem} words {lost} fell outside the kept sound")
for x in edit.get("broll", []) + edit.get("pops", []):      # a typo here should stop us now, not minutes into the render
    for side in ("from", "to", "until"):
        if side in x and tuple(x[side]) not in when:
            raise SystemExit(f"word {x[side]} is not in the video: {x.get('src') or x.get('draw') or x.get('say')}")
if "--plan" in sys.argv:
    for (si, i), (s, e) in when.items():
        print(f"[{si},{i}] {s / FPS:.2f}-{e / FPS:.2f}", end="  ")
    raise SystemExit(f"\n{base / FPS:.1f}s, shots {[(c.stem[-4:], round((b - a) / FPS, 1)) for c, a, b, _ in shots]}")


def save(name, x):
    with wave.open(str(d / name), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


save("voice.wav", np.concatenate(parts))

hook = edit.get("hook")
reel.captions(d / "captions.ass", words_out, set(), [[0, base]], None)
ass = (d / "captions.ass").read_text(encoding="utf-8")
(d / "captions.ass").write_text(ass, encoding="utf-8")


def cached(kind, make, *what):
    """Pieces stay in the work folder, so changing one thing only re-renders that piece."""
    out = d / f"{kind}-{hashlib.md5(repr((what, draft)).encode()).hexdigest()[:12]}.mp4"
    used.add(out.name)
    if not out.exists():
        tmp = out.with_suffix(".part.mp4")
        make(tmp)
        tmp.replace(out)
    return out


used = set()


def shoot(job):
    n, (clip, a, b, punch) = job
    # -ss lands on the exact frame because these clips are constant 30 fps; fps= keeps it so for others.
    vf = (f"fps={FPS}:start_time=0,trim=start_frame={a}:end_frame={b},setpts=PTS-STARTPTS,"
          f"scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
          f"crop=1080:1920:(iw-1080)/2:(ih-1920)*0.4,{HDR if hdr(clip) else ''}{edit['look'] + ',' if edit.get('look') else ''}format=yuv420p,setsar=1")
    plain = cached("shot", lambda out: run(["ffmpeg", "-v", "error", "-y", "-i", clip, "-an", "-vf", vf, "-r", FPS, "-threads", 4,
                                           *ENC, "-crf", 14, out]), clip.name, vf)
    zoom = pops.move(pops.zoom(n, b - a, punch))
    return cached("move", lambda out: run(["ffmpeg", "-v", "error", "-y", "-i", plain, "-vf", zoom, "-threads", 4, *ENC, "-crf", 14, out]),
                  plain.name, zoom)


def hdr(clip):
    return run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer",
                "-of", "csv=p=0", clip]).decode().strip().strip(",") in ("arib-std-b67", "smpte2084")


def cutaway(job):
    n, b = job
    a, z = round(when[tuple(b["from"])][0]), round(when[tuple(b["until"])][0] if "until" in b else when[tuple(b["to"])][1] + b.get("extra", 0) * FPS)
    if b.get("draw"):
        k, code = z - a, hashlib.md5(Path(screens.__file__).read_bytes()).hexdigest()
        return a, z, cached("cut", lambda out: draw(out, b, k), b["draw"], b.get("args"), k, code)
    src, still = d / b["src"], Path(b["src"]).suffix in (".png", ".jpg")
    crop = f"crop={b['crop']}," if b.get("crop") else ""
    k = z - a
    if b.get("fit") == "panel":
        g = (f"[0:v]{crop}fps={FPS},split[x][y];[x]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,"
             f"boxblur=30:3,eq=brightness=-0.12[bg];[y]scale=1080:-2:flags=lanczos[fg];[bg][fg]overlay=0:(H-h)*0.38[v]")
    elif b.get("scroll"):
        g = f"[0:v]{crop}fps={FPS},scale=1080:-2,crop=1080:1920:0:'min(ih-1920,{b['scroll']}*n/{k})'[v]"
    else:
        g = f"[0:v]{crop}fps={FPS},scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,crop=1080:1920[v]"
    drift = "" if b.get("scroll") else pops.move(pops.zoom(n % 2 * 2, k)) + ","
    g += f";[v]{drift}format=yuv420p,setsar=1[o]"
    return a, z, cached("cut", lambda out: run(["ffmpeg", "-v", "error", "-y", *(["-loop", 1] if still else ["-ss", b.get("start", 0)]), "-i", src,
         "-filter_complex", g, "-map", "[o]", "-frames:v", k, "-r", FPS, *ENC, "-crf", 14, out]), b["src"], b.get("start"), g, k)


def draw(out, b, k):
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", str(FPS), "-i", "-",
                           "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1", *ENC, "-crf", "14", str(out)], stdin=subprocess.PIPE)
    for f in range(k):
        ff.stdin.write(getattr(screens, b["draw"])(f, k, *b.get("args", [])).tobytes())
    ff.stdin.close()
    if ff.wait():
        raise SystemExit(f"could not draw {b['draw']}")


timed = [(round(when[tuple(p["from"])][0]), round(max(when[tuple(p["to"])][1] + 8, when[tuple(p["from"])][0] + 0.8 * FPS)), p)
         for p in edit.get("pops", [])]
titled = [(0, round(hook[1] * FPS), dict(title=hook[0]))] if hook else []
pops.strip(d / "pops.mov", titled + timed, base, FPS)
with ThreadPoolExecutor(2) as pool:
    shot_files = list(pool.map(shoot, enumerate(shots)))
    cuts = list(pool.map(cutaway, enumerate(edit.get("broll", []))))
effects = np.zeros(base * step + SR * 2)
if edit.get("sounds"):
    for a, x, usual, loud in [(c[0], b, "whoosh", 0.10) for c, b in zip(cuts, edit.get("broll", []))] + [(a, p, "pop", 0.16) for a, _, p in timed]:
        name = x.get("sound", usual)
        if name:
            s, i = getattr(sounds, name)() * (0.3 if "sound" in x else loud), round((a / FPS + x.get("late", 0)) * SR)
            effects[i:i + len(s)] += s[:len(effects) - i]
m = edit.get("music")
if m:
    raw = run(["ffmpeg", "-v", "error", "-ss", m.get("start", 0), "-i", d / m["src"], "-t", base / FPS, "-ac", 1, "-ar", SR, "-f", "f32le", "-"])
    tune = np.frombuffer(raw, np.float32).astype(float)
    tune, t = tune * m["gain"] * 0.1 / np.sqrt(np.mean(tune ** 2)), np.arange(len(tune)) / SR
    end = base / FPS
    marks = [(0, 1), (end - 1, 1), (end, 0)]
    if "stop" in m:
        a, z = when[tuple(m["stop"])][0] / FPS, when[tuple(m["back"])][0] / FPS
        marks[1:1] = [(a - 0.08, 1), (a, 0), (z - 0.05, 0), (z, 1)]
    effects[:len(tune)] += tune * np.interp(t, *zip(*marks))
save("effects.wav", effects[:base * step])
(d / "shots.txt").write_text("".join(f"file '{p.name}'\n" for p in shot_files))
g, last = [], "0:v"
for n, (a, z, _) in enumerate(cuts):
    g.append(f"[{n + 2}:v]setpts=PTS-STARTPTS+{a}/{FPS}/TB[b{n}];[{last}][b{n}]overlay=eof_action=pass:enable='between(n,{a},{z - 1})'[o{n}]")
    last = f"o{n}"
g.append(f"[{last}][{len(cuts) + 2}:v]overlay=0:'{pops.TOP}+{(hook[2] if hook and len(hook) > 2 else 0)}*lt(t,{hook[1] if hook else 0}-0.01)':eof_action=pass[p];[p]ass=captions.ass[v]")
g.append("[1:a]highpass=f=80,afftdn=nr=12:nf=-40,deesser,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2,"
         f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample={SR}[voice]")
g.append(f"[voice][{len(cuts) + 3}:a]amix=2:normalize=0:duration=first,alimiter=limit=0.84:level=0[a]")
(d / "graph.txt").write_text(";".join(g), encoding="utf-8")
out = ROOT / "finished" / f"{edit['name']}.mp4"
run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", "shots.txt", "-i", "voice.wav", *sum((["-i", c[2].name] for c in cuts), []), "-i", "pops.mov", "-i", "effects.wav",
     "-/filter_complex", "graph.txt", "-map", "[v]", "-map", "[a]", "-t", base / FPS, "-r", FPS, *ENC, "-crf", 21,
     "-maxrate", "10M", "-bufsize", "20M", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
     "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "render.mp4"], cwd=d)
(d / "render.mp4").replace(out)
(d / "voice.wav").unlink(); (d / "effects.wav").unlink(); (d / "pops.mov").unlink()
for p in [*d.glob("shot-*.mp4"), *d.glob("cut-*.mp4"), *d.glob("move-*.mp4")]:
    if p.name not in used:
        p.unlink()
print(f"{out.name}: {base / FPS:.1f}s, {len(shots)} talking shots, {len(cuts)} cutaways, {len(timed)} pop-ups, {out.stat().st_size / 1e6:.1f} MB")
