#!/usr/bin/env python3
"""End-to-end checks against a built binary: python3 tools/e2e.py dist/snipsilence [GROUP...]. Needs FFmpeg.

Each group runs in a process and folder of its own, all at the same time."""
import array, atexit, hashlib, os, re, shutil, subprocess, sys, tempfile
import xml.etree.ElementTree as ET
from fractions import Fraction

BIN = os.path.abspath(sys.argv[1])
GROUPS = ("sound", "long", "ntsc", "pal", "sixty", "many", "lists", "hdr", "files", "errors")
if len(sys.argv) != 3:
    runs = [subprocess.Popen([sys.executable, __file__, BIN, g], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for g in sys.argv[2:] or GROUPS]
    for r in runs: print(r.communicate()[0], end="")
    bad = sum(r.returncode != 0 for r in runs)
    print("all fine" if not bad else f"{bad} groups failed")
    sys.exit(bool(bad))
group = sys.argv[2]
work = tempfile.mkdtemp(prefix="snipsilence-test-")
atexit.register(shutil.rmtree, work, True)
os.chdir(work)
failed = 0

def sh(*a, ok=True):
    r = subprocess.run(a, capture_output=True, text=True)
    if ok and r.returncode: sys.exit(f"{a}: {r.stderr}")
    return r
def check(name, good, info=""):
    global failed
    print(("ok   " if good else "FAIL ") + name + ("" if good else f": {info}"))
    failed += not good
def ff(*a): sh("ffmpeg", "-nostdin", "-v", "error", "-y", *a)
def tone(path, seconds, on, extra=()):
    ff("-f", "lavfi", "-i", f"aevalsrc='if({on},0.25*sin(2*PI*440*t),0.0005*sin(2*PI*90*t))':s=48000:d={seconds}", *extra, path)
def seconds(path, stream):
    r = sh("ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", "stream=duration", "-of", "csv=p=0", path)
    return float(r.stdout.split()[0].strip(","))
def starts_audio(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "8000", "-af", "aresample=async=1:first_pts=0", "-f", "s16le", "-"], capture_output=True).stdout
    v = array.array("h", raw); w = 40
    loud = [max(map(abs, v[i:i + w]), default=0) > 1500 for i in range(0, len(v), w)]
    return [i * w / 8000 for i in range(1, len(loud)) if loud[i] and not any(loud[max(0, i - 8):i])]
def starts_video(path, fps):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-vf", "scale=1:1,format=gray", "-f", "rawvideo", "-"], capture_output=True).stdout
    return [i / fps for i in range(1, len(raw)) if raw[i] > 128 and raw[i - 1] <= 128]
def loudness(path):
    err = sh("ffmpeg", "-nostdin", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-").stderr
    tail = err[err.rindex("Summary"):]
    return float(re.search(r"I:\s+(-?[\d.]+)", tail)[1]), float(re.search(r"Peak:\s+(-?[\d.]+)", tail)[1])

ON = "between(mod(t,3),1,2)"
def frames(path):
    return int(sh("ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", path).stdout.strip().strip(","))
def video(fps):
    ff("-f", "lavfi", "-i", f"color=black:s=320x240:r={fps}:d=60,drawbox=c=white:t=fill:enable='{ON}'",
       "-f", "lavfi", "-i", f"aevalsrc='if({ON},0.25*sin(2*PI*440*t),0)':s=44100:d=60", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "in.mp4")
tone("talk.wav", 30, ON)

if group == "sound":
    before = hashlib.sha256(open("talk.wav", "rb").read()).hexdigest()
    r = sh(BIN, "talk.wav")
    # 10 tones of 1 s, each with 0.12 s on both sides, and up to 0.02 s more where a tone fades.
    check("WAV has the expected length", -0.05 < seconds("talk-snipsilence.wav", "a:0") - 12.4 < 0.4, r.stdout)
    check("input is untouched", before == hashlib.sha256(open("talk.wav", "rb").read()).hexdigest())
    i, peak = loudness("talk-snipsilence.wav")
    check("loudness is -14 LUFS", abs(i + 14) < 0.7, i)
    check("true peak stays below -1 dB", peak <= -0.8, peak)
    check("no temporary files stay", sorted(os.listdir(".")) == ["talk-snipsilence.wav", "talk.wav"], os.listdir("."))
    check("an existing result is kept", "--force" in sh(BIN, "talk.wav", ok=False).stderr)
    check("--force replaces it", sh(BIN, "--force", "talk.wav", ok=False).returncode == 0)
    check("the input can't be the result", "same file" in sh(BIN, "--force", "talk.wav", "-o", "./talk.wav", ok=False).stderr)
    r = sh(BIN, "--dry-run", "talk.wav", "-o", "x.wav")
    check("--dry-run writes nothing", not os.path.exists("x.wav") and r.stdout.count("  cut ") == 11, r.stdout)

    r = sh(BIN, "--shorten", "0.6", "talk.wav", "-o", "short.wav")
    check("--shorten leaves that much of each pause", -0.05 < seconds("short.wav", "a:0") - 16 < 0.4, r.stdout)
    r = subprocess.run([BIN, "talk.wav", "-o", "alone.wav"], capture_output=True, text=True, env={"PATH": "/nowhere"})
    check("WAV works without FFmpeg", r.returncode == 0 and open("alone.wav", "rb").read() == open("talk-snipsilence.wav", "rb").read(), r.stderr)
    r = subprocess.run([BIN, "nothing.mp3"], capture_output=True, text=True, env={"PATH": "/nowhere"})
    check("a missing file is named before a missing FFmpeg", "not found" in r.stderr, r.stderr)

    for name, codec in (("u8", "pcm_u8"), ("s16", "pcm_s16le"), ("s32", "pcm_s32le"), ("f32", "pcm_f32le"), ("f64", "pcm_f64le")):
        ff("-i", "talk.wav", "-c:a", codec, "-ac", "1", "-ar", "22050", f"{name}.wav")
        r = sh(BIN, "--force", f"{name}.wav", "-o", "kind.wav", ok=False)
        check(f"{name} WAV", r.returncode == 0 and -0.05 < seconds("kind.wav", "a:0") - 12.4 < 0.4, r.stdout + r.stderr)

    tone("song.mp3", 9, ON)
    sh(BIN, "song.mp3")
    check("MP3 in, MP3 out", abs(seconds("song-snipsilence.mp3", "a:0") - 3.8) < 0.2, seconds("song-snipsilence.mp3", "a:0"))

if group == "long":
    ff("-stream_loop", "19", "-i", "talk.wav", "-c", "copy", "long.wav")
    sh(BIN, "long.wav")
    r = subprocess.run([sys.executable, "-c", "import resource,subprocess,sys; subprocess.run(sys.argv[1:],check=True,stdout=subprocess.DEVNULL); print(resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss)", BIN, "--force", "long.wav"], capture_output=True, text=True)
    mb = int(r.stdout) / (2**20 if sys.platform == "darwin" else 2**10)
    check("10 minutes need less than 100 MB", mb < 100, mb)
    i, peak = loudness("long-snipsilence.wav")
    check("long sound has the right loudness too", abs(i + 14) < 0.7 and peak <= -0.8, (i, peak))

RATES = {"ntsc": "30000/1001", "pal": "25/1", "sixty": "60/1"}
if group in RATES:
    fps = RATES[group]
    n, d = map(int, fps.split("/"))
    out = f"v{n}.mp4"
    video(fps)
    sh(BIN, "--force", "in.mp4", "-o", out)
    a, v = starts_audio(out), starts_video(out, n / d)
    drift = max((abs(x - y) for x, y in zip(a, v)), default=9)
    check(f"{fps} fps: sound and picture stay together", len(a) == len(v) == 20 and drift < 1.5 * d / n + 0.005, (len(a), len(v), drift))
    check(f"{fps} fps: both streams are equally long", abs(seconds(out, "a:0") - seconds(out, "v:0")) < 0.06, (seconds(out, "a:0"), seconds(out, "v:0")))

if group == "sixty":
    r = sh(BIN, "--fast", "in.mp4", "-o", "fast.mp4", ok=False)
    sh(BIN, "--force", "in.mp4", "-o", "slow.mp4")
    a, v = (starts_audio("fast.mp4"), starts_video("fast.mp4", 60)) if not r.returncode else ([], [])
    check("--fast gives the same cuts", len(a) == len(v) == 20 and frames("fast.mp4") == frames("slow.mp4") and max(abs(x - y) for x, y in zip(a, v)) < 0.03, r.stderr)

if group == "many":
    ff("-f", "lavfi", "-i", "color=black:s=64x64:r=30:d=900,drawbox=c=white:t=fill:enable='lt(mod(t,0.9),0.3)'",
       "-f", "lavfi", "-i", "aevalsrc='if(lt(mod(t,0.9),0.3),0.25*sin(2*PI*440*t),0)':s=48000:d=900", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-shortest", "many.mp4")
    r = sh(BIN, "many.mp4", "--keep", "0.05", ok=False)
    a, v = starts_audio("many-snipsilence.mp4") if not r.returncode else [], starts_video("many-snipsilence.mp4", 30) if not r.returncode else []
    drift = max((abs(x - y) for x, y in zip(a, v)), default=9)
    check("1000 cuts stay together", len(a) == len(v) >= 998 and drift < 0.055, (r.stderr, len(a), len(v), drift))

if group == "lists":
    video("30000/1001")
    ff("-i", "in.mp4", "-c:v", "copy", "-timecode", "01:00:59;28", "-c:a", "copy", "camera & 1.mp4")
    sh(BIN, "camera & 1.mp4", "-o", "camera.mp4")
    sh(BIN, "--export", "edl", "camera & 1.mp4")
    sh(BIN, "--export", "fcpxml", "camera & 1.mp4")
    check("results can be read by others", all(os.stat(f).st_mode & 0o044 for f in ("camera.mp4", "camera & 1-snipsilence.edl")))
    n = frames("camera.mp4")
    root = ET.parse("camera & 1-snipsilence.fcpxml").getroot()
    t = lambda e, k: Fraction(e.get(k).rstrip("s"))
    clips = root.findall(".//asset-clip")
    at = 0
    for c in clips:
        if t(c, "offset") != at: break
        at += t(c, "duration")
    start = t(root.find(".//asset"), "start")
    check("FCPXML is gapless and as long as the video", at == t(root.find(".//sequence"), "duration") == Fraction(n * 1001, 30000), (at, n))
    # 01:00:59;28 is frame 109690: 107892 for the hour and 1798 after it.
    check("FCPXML counts from the camera's timecode", start == Fraction(109690 * 1001, 30000) and all(t(c, "start") >= start for c in clips), start)
    lines = [l.split() for l in open("camera & 1-snipsilence.edl") if re.match(r"\d+ ", l)]
    check("EDL has the same cuts", len(lines) == len(clips) == 20 and all(x[7] == y[6] for x, y in zip(lines, lines[1:])) and lines[0][6] == "01:00:00;00", lines[:2])

if group == "hdr":
    ff("-f", "lavfi", "-i", f"color=black:s=320x240:r=25:d=12,drawbox=c=white:t=fill:enable='{ON}',format=yuv420p10le,setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc", "-i", "talk.wav", "-shortest",
       "-c:v", "libx265", "-x265-params", "log-level=error", "-tag:v", "hvc1", "hdr.mp4")
    for extra in ((), ("--fast",)):
        sh(BIN, "--force", *extra, "hdr.mp4")
        r = sh("ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_name,pix_fmt,color_transfer", "-of", "csv=p=0", "hdr-snipsilence.mp4").stdout
        check(" ".join(("HDR stays HDR",) + extra), "hevc" in r and "10" in r and "arib-std-b67" in r, r)

if group == "files":
    video("30/1")
    os.mkdir("results")
    r = sh(BIN, "talk.wav", "nope.wav", "in.mp4", "-o", "results", ok=False)
    check("several files, one of them bad", r.returncode == 1 and "nope.wav: not found" in r.stderr and sorted(os.listdir("results")) == ["in-snipsilence.mp4", "talk-snipsilence.wav"], (r.stderr, os.listdir("results")))
    check("several files need a folder", "folder" in sh(BIN, "talk.wav", "in.mp4", "-o", "one.mp4", ok=False).stderr)
    sh(BIN, "in.mp4", "-o", "sound.mp3")
    check("only the sound of a video", sh("ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", "sound.mp3").stdout.split() == ["audio"])

    tone("it's 50% [ok], x;y.wav", 6, ON)
    check("odd file names", sh(BIN, "it's 50% [ok], x;y.wav", "-o", "it's done: 100%.m4a", ok=False).returncode == 0)
    tone("late.m4a", 12, ON)
    ff("-f", "lavfi", "-i", "color=black:s=320x240:r=30:d=12", "-itsoffset", "0.5", "-i", "late.m4a", "-c:a", "copy", "-pix_fmt", "yuv420p", "late.mp4")
    r = sh(BIN, "late.mp4", "--dry-run")
    # Speech starts at 1.5 s, less the margin of 0.12 s. Without the offset it would be 0.9 s.
    check("late sound keeps its offset", re.search(r"cut 0:00\.0 to 0:01\.[34]", r.stdout), r.stdout)

if group == "errors":
    ff("-f", "lavfi", "-i", "color=black:s=64x64:d=1", "-pix_fmt", "yuv420p", "mute.mp4")
    check("video without sound", "has no sound" in sh(BIN, "mute.mp4", ok=False).stderr)
    ff("-f", "lavfi", "-i", "anullsrc=d=5", "silent.wav")
    check("only silence", "too close" in sh(BIN, "silent.wav", ok=False).stderr)
    open("text.wav", "w").write("hello")
    check("not a sound file", "text.wav" in sh(BIN, "text.wav", ok=False).stderr)
    check("missing file", "not found" in sh(BIN, "nope.wav", ok=False).stderr)
    check("failures leave no temporary files", not [f for f in os.listdir(".") if f.endswith(".tmp")])

sys.exit(bool(failed))
