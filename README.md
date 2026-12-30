# SnipSilence

[![BloodPkg](https://bloodpkg.org/badge/fires0ldier/snipsilence.svg)](https://bloodpkg.org/pkg/fires0ldier/snipsilence/)

Removes the pauses from speech recordings and sets their loudness, for videos and sound files.

```text
$ snipsilence talk.mp4
voice -22 dB, background -72 dB, 50 parts kept, 5:00.0 -> 4:25.2
wrote talk-snipsilence.mp4
```

- It finds speech by itself, in quiet rooms and over noise or soft music. Quiet word endings stay.
- Cuts fall on whole video frames, so sound and picture stay together. The tests check this with 1000 cuts in one video.
- Every cut has a 5 ms fade, so nothing clicks.
- The result has a loudness of -14 LUFS with peaks below -1 dB. YouTube plays videos at about that level.
- It can write a cut list for your video editor instead of a finished video.
- Your original file is never changed, and everything happens on your computer.

It is written in [Blood](https://github.com/anomalyco/blood). FFmpeg reads and writes the media files; WAV files work without it.

## Install

It runs on Macs with Apple silicon and on Linux. For anything but WAV files you also need FFmpeg: `brew install ffmpeg` or `sudo apt install ffmpeg`.

Pick `macos-arm64`, `linux-x86_64` or `linux-arm64`:

```sh
curl -fsSL https://github.com/FireS0ldier/snipsilence/releases/latest/download/snipsilence-macos-arm64.tar.gz | tar -xz
sudo mkdir -p /usr/local/bin && sudo mv snipsilence-macos-arm64/snipsilence /usr/local/bin/
```

Each release has a `SHA256SUMS.txt` to check the downloads against. The Mac program isn't signed by Apple, so macOS blocks it if you download it with a browser; with `curl` it runs.

To build it yourself, install Blood 0.0.26, and on Linux Clang 16 or newer:

```sh
git clone https://github.com/FireS0ldier/snipsilence && cd snipsilence
mkdir -p dist && blood build snipsilence.main -o dist/snipsilence
```

## Use

```sh
snipsilence --dry-run talk.mp4            # show the cuts, write nothing
snipsilence talk.mp4                      # writes talk-snipsilence.mp4
snipsilence *.mp4 -o finished             # several files, into the folder "finished"
snipsilence --shorten 0.4 talk.mp4        # shorten pauses to 0.4 s instead
snipsilence --keep 0.2 talk.mp4           # leave more air around speech
snipsilence --export fcpxml talk.mp4      # cut list for a video editor
snipsilence talk.mp4 -o talk.mp3          # only the sound
```

| Option | Meaning | Default |
|---|---|---|
| `-o`, `--output` | Name of the result, or an existing folder | input name plus `-snipsilence` |
| `--pause` | Shortest pause to remove, in seconds | 0.5 |
| `--keep` | Quiet time left on each side of speech, in seconds | 0.12 |
| `--shorten` | Shorten long pauses to this many seconds instead | |
| `--threshold` | Treat everything below this level as quiet, in dB | finds speech by itself |
| `--loudness` | Target loudness in LUFS | -14 |
| `--no-loudness` | Leave the loudness alone | |
| `--fast` | Write videos faster, with the Mac's own encoder or a quicker setting elsewhere; files get larger | |
| `--export` | Write a cut list instead: `edl` or `fcpxml` | |
| `--dry-run` | Only show what would be removed | |
| `--force` | Replace existing results | |

## Cut lists

`--export` writes the cuts for a video editor, so that you can change them there. Nothing is encoded, and the loudness stays as it is. `fcpxml` is Final Cut Pro XML; `edl` is the older CMX 3600 format, made for up to 999 cuts. Both count from the timecode of your camera if the video has one.

The tests check the numbers in these files, but nobody has tried them in every editor yet. [Tell us](https://github.com/FireS0ldier/snipsilence/issues) if yours has trouble.

## Limits

- It listens for speech, not for words: "um" stays in, and so do loud breaths, coughs and other noises.
- Music nearly as loud as the voice hides pauses. When music starts, its first seconds may stay.
- Very quiet words in a noisy recording can get lost. Look at `--dry-run` first, or set `--threshold` yourself.
- While it works, it needs disk space next to the result: about 2.5 GB per hour of recording, plus the result itself.
- Videos are encoded again, as H.264, or as 10-bit HEVC if they are HDR. Dolby Vision data is lost.
- Only the first sound track is used, and the result is stereo.
- Variable frame rates become fixed ones.

## Development

```sh
blood check && blood lint && blood test
mkdir -p dist && blood build snipsilence.main -o dist/snipsilence && python3 tools/e2e.py dist/snipsilence
```

A tag such as `v0.2.0` builds the downloads and drafts a release. Changes are listed in the [changelog](CHANGELOG.md).

## License

[MIT](LICENSE)
