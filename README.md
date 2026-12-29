# SnipSilence

Removes the pauses from speech recordings and sets their loudness, for videos and sound files.

```text
$ snipsilence speech.wav
quiet below -45.0 dB, 4 parts kept, 0:13.2 -> 0:07.5
wrote speech-snipsilence.wav
```

- It measures the background noise and your voice, and picks the level in between by itself.
- Cuts fall on whole video frames, so sound and picture stay together. The tests check this with 1000 cuts in one video.
- Every cut has a 5 ms fade, so nothing clicks.
- The result has a loudness of -14 LUFS with peaks below -1 dB. YouTube plays videos at about that level.
- Your original file is never changed.
- Everything happens on your computer.

It is written in [Blood](https://github.com/anomalyco/blood). FFmpeg reads and writes the media files; WAV files work without it.

## Install

There are no ready-made downloads yet. You need Blood 0.0.26, and FFmpeg 7 or newer (`brew install ffmpeg`).

```sh
git clone https://github.com/FireS0ldier/snipsilence && cd snipsilence
mkdir -p dist && blood build snipsilence.main -o dist/snipsilence
```

It has been tested on macOS only.

## Use

```sh
snipsilence --dry-run talk.mp4       # show the cuts, write nothing
snipsilence talk.mp4                 # writes talk-snipsilence.mp4
snipsilence --pause 0.8 talk.mp4     # keep pauses shorter than 0.8 s
snipsilence --keep 0.2 talk.mp4      # leave more air around speech
snipsilence -o voice.wav talk.wav
```

| Option | Meaning | Default |
|---|---|---|
| `-o`, `--output` | Name of the result | input name plus `-snipsilence` |
| `--pause` | Shortest pause to remove, in seconds | 0.5 |
| `--keep` | Quiet time left on each side of speech, in seconds | 0.12 |
| `--threshold` | Level below which it is quiet, in dB | measured |
| `--loudness` | Target loudness in LUFS | -14 |
| `--no-loudness` | Leave the loudness alone | |
| `--dry-run` | Only show what would be removed | |
| `--force` | Replace an existing result | |

## Limits

- It goes by loudness, not by words. Loud background music hides pauses, and "um" stays in.
- Very quiet words can fall below the measured level. Look at `--dry-run` first, or set `--threshold` lower.
- The sound is held in memory: a 30-minute video needed about 2 GB.
- Videos are encoded again, as H.264, or as 10-bit HEVC if they are HDR. Dolby Vision data is lost.
- Only the first sound track is used, and the result is stereo.
- Variable frame rates become fixed ones.

## Development

```sh
blood check && blood lint && blood test
mkdir -p dist && blood build snipsilence.main -o dist/snipsilence && python3 tools/e2e.py dist/snipsilence
```

## License

[MIT](LICENSE)
