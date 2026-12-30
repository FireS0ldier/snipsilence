# Changelog

## 0.2.0

- Finds speech by its own sound instead of a fixed level: soft word endings such as "s" and "t" stay, hum and rumble don't count, and the background may change during a recording.
- Works on Linux, and with FFmpeg versions before 7.
- Needs less than 100 MB of memory, however long the recording is. It was about 2 GB for 30 minutes.
- Takes several files at once, and a folder for the results.
- `--shorten` shortens pauses instead of removing them.
- `--export` writes a cut list for video editors, as EDL or Final Cut Pro XML.
- `--fast` uses the Mac's own video encoder.
- Shows its progress in a terminal.
- Reads more kinds of WAV files, and saves only the sound of a video if the result is a sound file.
- Fixed: cuts drifted in WAV files with sample rates such as 22050 Hz.

## 0.1.0

- First version.
