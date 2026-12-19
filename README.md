# Delivery Wrapped

A satirical "Wrapped" video of your year in food delivery: every drop-off photo the
courier took of your food sitting at your door, turned into a deliberately cheesy,
badly edited vertical slideshow. Comic Sans, Papyrus, starbursts, random cheesy
transitions, a crooked watermark and a stats recap at the end.

Output is a 1080×1920 30 fps MP4, ready for Stories and Reels.

## What you need

- macOS works best, because the cheesy fonts are already installed. Linux and Windows
  fall back to other fonts.
- Python 3.9+ with Pillow 10.1+ (`pip install pillow`)
- `ffmpeg` / `ffprobe` (`brew install ffmpeg`)
- Your delivery emails. DoorDash's "no-contact delivery" emails include a photo
  of the drop-off. Other services may work if their emails include a photo link.

## Quick start

> Using a coding agent? Point it at [`CLAUDE.md`](CLAUDE.md). It has the full
> step-by-step workflow, including how to pull the photos out of your email.

1. **Collect your photos.** Fill in a `batch.tsv` file, tab-separated with no header,
   one line per delivery:
   ```
   <unique id>	<YYYY-MM-DD>	<restaurant>	<photo url>
   ```
   Then run `./fetch_batch.sh`. It appends the rows to `photos.tsv` and downloads each
   photo to `photos/<date>-<id>.jpg`.
2. **Build the video:**
   ```
   python3 build.py                          # this year's photos -> build/wrapped.mp4
   python3 build.py --year 2026 --service "Uber Eats" --watermark "(c) my porch"
   ```
3. **Add music** (optional):
   ```
   ./add_music.sh song.m4a                   # trims or loops the song to fit, with a 3 s fade-out
   ./add_music.sh song.m4a --fit             # re-times the slideshow to match the song's length
   MUSIC_START=10.3 ./add_music.sh song.m4a  # skips a silent intro
   ```
   The output is `build/wrapped_music.mp4`.

## Customizing

Everything is in `build.py`:
- `QUIPS`: the starburst captions on each photo
- `XFADES`: the pool of ffmpeg transitions
- `PHOTO_DUR`, `CARD_DUR`, `MONTH_DUR`: pacing
- `main()`: the title, month, stats and end cards

Each build uses the year as its random seed, so it's repeatable. Change `random.seed(...)`
to get a different shuffle.

## Privacy

Drop-off photos show your front door, and the photo links in your emails are signed
URLs. `photos/`, `photos.tsv` and `build/` are git-ignored, so they don't end up in
your repo if you make it public.
