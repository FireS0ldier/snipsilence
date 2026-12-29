#!/usr/bin/env python3
"""End-to-end checks against a built binary: python3 tools/e2e.py dist/snipsilence. Needs FFmpeg."""
import array, atexit, hashlib, os, re, shutil, subprocess, sys, tempfile

BIN = os.path.abspath(sys.argv[1])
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
tone("talk.wav", 30, ON)
before = hashlib.sha256(open("talk.wav", "rb").read()).hexdigest()
r = sh(BIN, "talk.wav")
# 10 tones of 1 s, each with 0.12 s on both sides.
check("WAV has the expected length", abs(seconds("talk-snipsilence.wav", "a:0") - 12.4) < 0.1, r.stdout)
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

for fps in ("30000/1001", "25/1", "60/1"):
    n, d = map(int, fps.split("/"))
    out = f"v{n}.mp4"
    ff("-f", "lavfi", "-i", f"color=black:s=320x240:r={fps}:d=60,drawbox=c=white:t=fill:enable='{ON}'",
       "-f", "lavfi", "-i", f"aevalsrc='if({ON},0.25*sin(2*PI*440*t),0)':s=44100:d=60", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", "in.mp4")
    sh(BIN, "--force", "in.mp4", "-o", out)
    a, v = starts_audio(out), starts_video(out, n / d)
    drift = max((abs(x - y) for x, y in zip(a, v)), default=9)
    check(f"{fps} fps: sound and picture stay together", len(a) == len(v) == 20 and drift < 1.5 * d / n + 0.005, (len(a), len(v), drift))
    check(f"{fps} fps: both streams are equally long", abs(seconds(out, "a:0") - seconds(out, "v:0")) < 0.06, (seconds(out, "a:0"), seconds(out, "v:0")))

ff("-f", "lavfi", "-i", "color=black:s=64x64:r=30:d=900,drawbox=c=white:t=fill:enable='lt(mod(t,0.9),0.3)'",
   "-f", "lavfi", "-i", "aevalsrc='if(lt(mod(t,0.9),0.3),0.25*sin(2*PI*440*t),0)':s=48000:d=900", "-pix_fmt", "yuv420p", "-preset", "ultrafast", "-shortest", "many.mp4")
r = sh(BIN, "many.mp4", "--keep", "0.05", ok=False)
a, v = starts_audio("many-snipsilence.mp4") if not r.returncode else [], starts_video("many-snipsilence.mp4", 30) if not r.returncode else []
drift = max((abs(x - y) for x, y in zip(a, v)), default=9)
check("1000 cuts stay together", len(a) == len(v) >= 998 and drift < 0.055, (r.stderr, len(a), len(v), drift))

tone("late.m4a", 12, ON)
ff("-f", "lavfi", "-i", "color=black:s=320x240:r=30:d=12", "-itsoffset", "0.5", "-i", "late.m4a", "-c:a", "copy", "-pix_fmt", "yuv420p", "late.mp4")
r = sh(BIN, "late.mp4", "--dry-run")
check("late sound keeps its offset", "cut 0:00.0 to 0:01.4" in r.stdout, r.stdout)

tone("song.mp3", 9, ON)
sh(BIN, "song.mp3")
check("MP3 in, MP3 out", abs(seconds("song-snipsilence.mp3", "a:0") - 3.72) < 0.15, seconds("song-snipsilence.mp3", "a:0"))
tone("it's 50% [ok], x;y.wav", 6, ON)
check("odd file names", sh(BIN, "it's 50% [ok], x;y.wav", "-o", "it's done: 100%.m4a", ok=False).returncode == 0)

ff("-f", "lavfi", "-i", "color=black:s=64x64:d=1", "-pix_fmt", "yuv420p", "mute.mp4")
check("video without sound", "has no sound" in sh(BIN, "mute.mp4", ok=False).stderr)
ff("-f", "lavfi", "-i", "anullsrc=d=5", "silent.wav")
check("only silence", "too close" in sh(BIN, "silent.wav", ok=False).stderr)
open("text.wav", "w").write("hello")
check("not a sound file", "text.wav" in sh(BIN, "text.wav", ok=False).stderr)
check("missing file", "not found" in sh(BIN, "nope.wav", ok=False).stderr)
check("failures leave no temporary files", not [f for f in os.listdir(".") if f.endswith(".tmp")])
print("all fine" if not failed else f"{failed} failed")
sys.exit(bool(failed))
