"""Turn raw talking footage into a vertical reel.

  reel.py                      edit every clip in footage/ that has no finished reel yet
  reel.py prep  CLIP           transcribe only: writes work/<clip>/transcript.txt and frame.jpg
  reel.py render CLIP [opts]   cut, crop, caption, clean the voice, export to finished/

Options for render:
  --cut 12-30,45    also remove these word numbers (from transcript.txt)
  --keep 3-9        keep these word numbers even if the automatic pass removed them
  --hook "TEXT"     big title over the first 2.5 seconds
  --crop-x 0.5      which part of a sideways video to keep (0 left, 1 right)
  --closer 1.15     crop in for a tighter shot, e.g. when there is a lot of space above the head
  --crop-y 0.5      with --closer: what to keep vertically (0 top, 1 bottom, so 1 trims headroom)
  --music FILE      quiet background music that ducks under the voice
  --no-zoom         turn off the moving zooms
  --no-pops         turn off the pop-up cards on words like money, game or code (list in pops.py)
Raw footage is never changed or deleted.
"""
import argparse, json, os, re, subprocess, sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parent
FPS, SR = 30, 48000
for _f in ("footage", "finished"):
    (ROOT / _f).mkdir(exist_ok=True)
# A speech model name (downloaded into models/ the first time) or the folder of one you already have.
MODEL = os.environ.get("REEL_MODEL", "small.en")
VIDEO = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm"}
FILLER = {"um", "umm", "uh", "uhh", "uhm", "erm", "hmm", "mm"}
norm = lambda w: re.sub(r"[^a-z0-9']", "", w.lower())


def run(cmd, **kw):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, **kw)
    if r.returncode:
        sys.exit("ffmpeg failed:\n" + r.stderr.decode(errors="replace")[-2500:])
    return r.stdout


def work(clip):
    d = ROOT / "work" / clip.stem
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_audio(clip, rate=SR):
    # aresample=async keeps phone audio lined up with the picture
    raw = run(["ffmpeg", "-v", "error", "-i", clip, "-map", "0:a:0", "-ac", 1, "-af",
               "aresample=async=1:first_pts=0", "-ar", rate, "-f", "f32le", "-"])
    return np.frombuffer(raw, np.float32)


def prep(clip):
    d = work(clip)
    from faster_whisper import WhisperModel
    model = WhisperModel(MODEL, download_root=str(ROOT / "models"), device="cpu", compute_type="int8", cpu_threads=4)
    segs, _ = model.transcribe(load_audio(clip, 16000), language="en", word_timestamps=True, beam_size=5,
                               vad_filter=True, condition_on_previous_text=False,
                               initial_prompt="Um, so, uh, I was, I was like, you know, um...")
    words = [dict(w=w.word.strip(), s=round(float(w.start), 3), e=round(float(w.end), 3))
             for s in segs for w in s.words]
    # Transcript timings smear across pauses, so pull each word inside the sound it overlaps most.
    runs = speech_runs(load_audio(clip))
    for w in words:
        a, b = max(runs, key=lambda r: min(w["e"], r[1]) - max(w["s"], r[0]), default=(0, 0))
        if min(w["e"], b) - max(w["s"], a) > 0.03:
            w["s"], w["e"] = round(float(max(w["s"], a)), 3), round(float(min(w["e"], b)), 3)
    if not words:
        sys.exit(f"No speech found in {clip.name}")
    (d / "words.json").write_text(json.dumps(words), encoding="utf-8")
    run(["ffmpeg", "-v", "error", "-y", "-ss", words[0]["s"], "-i", clip, "-frames:v", 1,
         "-vf", "scale=-2:720", d / "frame.jpg"])
    write_transcript(d, words, auto_remove(words))
    return words


def auto_remove(words):
    """Filler words, plus the first attempt when a line is restarted after a pause."""
    out, n = {}, [norm(w["w"]) for w in words]
    for i, w in enumerate(n):
        if w in FILLER:
            out[i] = "filler"
    for i in range(len(n) - 5):
        for j in range(i + 3, min(i + 26, len(n) - 2)):
            if n[i:i + 3] == n[j:j + 3] and words[j]["s"] - words[j - 1]["e"] >= 0.35:
                out.update({k: "retake" for k in range(i, j)})
    return out


def write_transcript(d, words, removed):
    lines, line = [], []
    for i, w in enumerate(words):
        if line and w["s"] - words[i - 1]["e"] > 0.5:
            lines.append(" ".join(line)); line = []
        line.append(f"{i}:" + (f"[-{w['w']}-]" if i in removed else w["w"]))
    lines.append(" ".join(line))
    (d / "transcript.txt").write_text("number:word, [-word-] is removed\n\n" + "\n".join(lines), encoding="utf-8")


def ranges(text):
    out = set()
    for part in filter(None, (text or "").split(",")):
        a, _, b = part.partition("-")
        out |= set(range(int(a), int(b or a) + 1))
    return out


def speech_runs(audio):
    """Loud stretches, found from the sound itself: more exact than the transcript's timings."""
    hop = SR // 50
    m = len(audio) // hop
    db = 20 * np.log10(np.sqrt((audio[:m * hop].reshape(m, hop) ** 2).mean(1)) + 1e-6)
    lo, hi = np.percentile(db, 10), np.percentile(db, 95)
    loud = db > max(lo + 0.35 * (hi - lo), hi - 32)
    runs = []
    for i in np.flatnonzero(loud):
        t = i / 50
        if runs and t - runs[-1][1] < 0.28:
            runs[-1][1] = t + 0.02
        else:
            runs.append([t, t + 0.02])
    return [r for r in runs if r[1] - r[0] >= 0.08]


def plan(audio, words, removed):
    """Stretches of the raw clip to keep, as (first frame, last frame) at FPS."""
    keep = []
    for a, b in speech_runs(audio):
        inside = [i for i, w in enumerate(words) if min(w["e"], b) - max(w["s"], a) > 0.03]
        if not any(i not in removed for i in inside):
            continue
        parts, start = [], max(0, a - 0.08)
        for i in inside:
            if i in removed:
                parts.append((start, words[i]["s"])); start = words[i]["e"]
        parts.append((start, b + 0.12))
        keep += [p for p in parts if p[1] - p[0] > 0.12
                 and any(i not in removed and min(words[i]["e"], p[1]) - max(words[i]["s"], p[0]) > 0.03 for i in inside)]
    total, frames = int(len(audio) / SR * FPS), []
    for a, b in keep:
        a, b = round(a * FPS), min(round(b * FPS), total)
        if frames and a <= frames[-1][1]:
            frames[-1][1] = max(b, frames[-1][1])
        elif b > a:
            frames.append([a, b])
    return frames


def stamp(t):
    t = max(0, round(t * 100))
    return f"{t // 360000}:{t // 6000 % 60:02}:{t // 100 % 60:02}.{t % 100:02}"


def captions(path, words, removed, frames, hook):
    timed, base = [], 0
    for a, b in frames:
        for i, w in enumerate(words):
            mid = (w["s"] + w["e"]) / 2 * FPS
            if i not in removed and a <= mid < b:
                timed.append([base + max(w["s"] * FPS, a) - a, base + min(w["e"] * FPS, b) - a, w["w"]])
        base += b - a
    groups = []
    for t in timed:
        g = groups[-1] if groups else None
        if g and t[2][:1] in "-," and len(t[2]) > 1:      # "Full" + "-time", "200" + ",000"
            g[-1][1:] = [t[1], g[-1][2] + t[2]]
            continue
        if g and len(g) < 3 and sum(len(x[2]) + 1 for x in g) + len(t[2]) <= 16 \
                and g[-1][2][-1] not in ".?!," and t[0] - g[-1][1] < 12:
            g.append(t)
        else:
            groups.append([t])
    clean = lambda s: re.sub(r"[{}\\]", "", s)
    ev = []
    for gi, g in enumerate(groups):
        nxt = groups[gi + 1][0][0] if gi + 1 < len(groups) else base
        for k, t in enumerate(g):
            end = g[k + 1][0] if k + 1 < len(g) else min(nxt, t[1] + 12)
            if end <= t[0]:
                continue
            txt = " ".join((r"{\c&H00E5FF&}%s{\c&HFFFFFF&}" if q == k else "%s")
                           % clean(x[2]).upper().rstrip(".,") for q, x in enumerate(g))
            ev.append(f"Dialogue: 0,{stamp(t[0] / FPS)},{stamp(end / FPS)},Cap,,0,0,0,,{txt}")
    if hook:
        ev.append(f"Dialogue: 1,0:00:00.00,{stamp(min(2.5, base / FPS))},Hook,,0,0,0,,{clean(hook)}")
    path.write_text(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,OutlineColour,BackColour,Bold,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV\n"
        "Style: Cap,Arial Black,84,&H00FFFFFF,&H00000000,&H80000000,0,1,7,2,2,110,150,460\n"
        "Style: Hook,Arial Black,72,&H00000000,&H00FFFFFF,&H00FFFFFF,0,3,18,0,8,125,190,340\n\n[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n" + "\n".join(ev), encoding="utf-8")
    return base


def render(clip, o):
    import wave
    d = work(clip)
    words = json.loads((d / "words.json").read_text(encoding="utf-8")) if (d / "words.json").exists() else prep(clip)
    removed = (set(auto_remove(words)) | ranges(o.cut)) - ranges(o.keep)
    write_transcript(d, words, removed)
    audio = load_audio(clip)
    frames = plan(audio, words, removed)
    if not frames:
        sys.exit("Nothing left after cutting")
    total = captions(d / "captions.ass", words, removed, frames, None)

    # Sound is cut to the sample here, so it can never drift from the picture.
    step, fade, parts = SR // FPS, np.linspace(0, 1, SR // 200, dtype=np.float32), []
    for a, b in frames:
        p = np.zeros((b - a) * step, np.float32)
        src = audio[a * step:b * step]
        p[:len(src)] = src
        p[:len(fade)] *= fade; p[-len(fade):] *= fade[::-1]
        parts.append(p)
    with wave.open(str(d / "voice.wav"), "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(SR)
        f.writeframes((np.clip(np.concatenate(parts), -1, 1) * 32767).astype("<i2").tobytes())

    info = json.loads(run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                           "stream=color_transfer", "-of", "json", clip]))["streams"][0]
    hdr = info.get("color_transfer") in ("arib-std-b67", "smpte2084")
    v = [f"fps={FPS}:start_time=0", "select='" + "+".join(f"between(n,{a},{b - 1})" for a, b in frames) + "'",
         f"setpts=N/{FPS}/TB", f"scale={round(540 * o.closer) * 2}:{round(960 * o.closer) * 2}:force_original_aspect_ratio=increase:flags=lanczos",
         f"crop=1080:1920:(iw-1080)*{o.crop_x}:(ih-1920)*{o.crop_y}"]
    if hdr:
        v.append("zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:param=0.6:desat=0,zscale=t=bt709:m=bt709:r=tv")
    v += ["format=yuv420p", "setsar=1"]
    import pops
    spoken, z, base = [], [], 0
    for n, (a, b) in enumerate(frames):
        starts = []
        for i, w in enumerate(words):
            if i not in removed and a <= (w["s"] + w["e"]) / 2 * FPS < b:
                spoken.append((base + max(w["s"] * FPS, a) - a, base + w["e"] * FPS - a, w["w"]))
                starts.append(round(max(w["s"] * FPS, a) - a))
        punch = min(starts, key=lambda x: abs(x - (b - a) / 2)) if starts and b - a > 1.8 * FPS else None
        z.append(f"between(on,{base},{base + b - a - 1})*{pops.zoom(n, b - a, punch, base)}")
        base += b - a
    if not o.no_zoom:
        v.append(pops.move("max(1," + "+".join(z) + ")"))
    extra = [] if o.no_pops else pops.auto(spoken, removed, FPS, 2.7 * FPS if o.hook else 0)
    if o.hook:
        extra.insert(0, (0, round(2.5 * FPS), dict(title=o.hook)))
    pops.strip(d / "pops.mov", extra, total, FPS)
    v.append(f"null[base];[2:v]null[pop];[base][pop]overlay=0:{pops.TOP}:eof_action=pass")
    v.append("ass=captions.ass")
    voice = "highpass=f=80,afftdn=nr=12:nf=-40,deesser,acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2"
    loud = f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample={SR}"
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", clip, "-i", "voice.wav", "-i", "pops.mov"]
    if o.music:
        cmd += ["-stream_loop", -1, "-i", Path(o.music).resolve()]
        a = (f"[1:a]{voice},asplit[v1][v2];[3:a]aresample={SR},volume=0.16[m];"
             f"[m][v2]sidechaincompress=threshold=0.03:ratio=6:release=400[mm];[v1][mm]amix=duration=first:normalize=0,{loud}[a]")
    else:
        a = f"[1:a]{voice},{loud}[a]"
    (d / "graph.txt").write_text("[0:v:0]" + ",".join(v) + "[v];" + a, encoding="utf-8")
    out = ROOT / "finished" / f"{clip.stem}.mp4"
    tmp = d / "render.mp4"
    run(cmd + ["-/filter_complex", "graph.txt", "-map", "[v]", "-map", "[a]", "-t", total / FPS, "-r", FPS,
               "-c:v", "libx264", "-preset", "veryfast", "-crf", 19, "-maxrate", "12M", "-bufsize", "24M",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
               "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", tmp.resolve()], cwd=d)
    tmp.replace(out)
    (d / "voice.wav").unlink(); (d / "pops.mov").unlink()
    print(f"{out.name}: {len(audio) / SR:.1f}s raw -> {total / FPS:.1f}s, {len(frames)} cuts, "
          f"{len(removed)} words removed, {out.stat().st_size / 1e6:.1f} MB")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode", nargs="?", default="auto", choices=["auto", "prep", "render"])
    p.add_argument("clip", nargs="?")
    for f in ("cut", "keep", "hook", "music"):
        p.add_argument("--" + f)
    p.add_argument("--crop-x", type=float, default=0.5)
    p.add_argument("--closer", type=float, default=1.0)
    p.add_argument("--crop-y", type=float, default=0.5)
    p.add_argument("--no-pops", action="store_true")
    p.add_argument("--no-zoom", action="store_true")
    o = p.parse_args()
    if o.mode == "auto":
        clips = [c for c in sorted((ROOT / "footage").iterdir()) if c.suffix.lower() in VIDEO
                 and not (ROOT / "finished" / f"{c.stem}.mp4").exists()]
        if not clips:
            print("No new clips in the footage folder.")
        for c in clips:
            render(c, o)
        return
    if not o.clip:
        p.error("name a clip")
    clip = Path(o.clip)
    clip = (clip if clip.exists() else ROOT / "footage" / o.clip).resolve()
    if not clip.exists():
        sys.exit(f"Can't find {o.clip}")
    if o.mode == "prep":
        prep(clip)
        print(work(clip) / "transcript.txt")
    else:
        render(clip, o)


if __name__ == "__main__":
    main()
