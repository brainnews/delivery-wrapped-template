# Delivery Wrapped — agent instructions

Goal: produce a cheesy "<Service> Wrapped <year>" slideshow video from the user's
food-delivery drop-off photos. The code is done. Your job is mostly **data gathering**:
find the photos in the user's email, download them, and run the build.

## Pipeline

```
email -> batch.tsv -> ./fetch_batch.sh -> photos.tsv + photos/*.jpg -> python3 build.py -> build/wrapped.mp4
                                                                       ./add_music.sh song -> build/wrapped_music.mp4
```

## Step 1: find the drop-off photos

Use whatever email access you have, such as a Gmail connector or MCP server. If you have
none, ask the user to forward or export the emails.

**DoorDash** (known to work):
- Search for `from:doordash.com subject:"no-contact delivery"` and narrow it to the
  target year, e.g. `after:2026/01/01 before:2027/01/01`. Page through all results.
- Each email body (fetch the full HTML or plain text) contains a link to the photo on
  `https://dasher-dropoff-photos.doordash.com/media/delivery_verification/...`.
  It's a signed URL, so in HTML decode `&amp;` to `&` before using it.
  Some no-contact emails have no photo. Skip those.
- The restaurant name is in the subject or body ("Your order from <Restaurant> ...").
  Keep the name as written. `build.py` strips a trailing location in parentheses,
  e.g. `Pad Thai (Barbara Jordan Blvd)` becomes `Pad Thai`.
- **Date:** convert the email's timestamp (usually UTC) to the **user's local time zone**
  before taking the date. Otherwise late-evening orders land on the next day. Ask the
  user for their time zone if you don't know it.
- **id:** use the email or message id. Any unique string without tabs works.

**Other services** (Uber Eats, Grubhub, Instacart, etc.): look for delivery-confirmation
emails that link or embed a photo. If the photo is an attachment rather than a link,
save it directly as `photos/<YYYY-MM-DD>-<id>.jpg` and add the row to `photos.tsv`
yourself, leaving the url column empty.

Signed photo URLs can expire, so download the photos soon after you collect the links.

## Step 2: download

Write the rows to `batch.tsv` (tab-separated, **no header**, columns: id, date, restaurant, url)
and run `./fetch_batch.sh`. It creates `photos.tsv` with a header if it's missing, skips ids
already in it, and prints `date restaurant http_code bytes` for each photo. Re-check any
line that isn't `200` or has a small byte count. You can work in batches; the script appends.

File naming is strict: `build.py` expects `photos/<date>-<id>.jpg` for every row in
`photos.tsv`, and it exits with an error that lists any missing files.

## Step 3: build

```
python3 build.py --year <YYYY> --service "<DoorDash|Uber Eats|...>" [--watermark "(c) my front door"]
```
- It takes about 2 minutes for 50 photos and prints `frames i/n` and `segments j/m` as it goes.
- Requirements: Python 3 with Pillow 10.1+ and ffmpeg/ffprobe. The fonts are macOS system
  fonts (Comic Sans MS Bold, Impact, Papyrus, Chalkduster). Elsewhere it falls back to
  other fonts and prints a warning.
- After building, open `build/wrapped.mp4` for the user (`open` on macOS).

## Step 4: music (once the user provides a track)

- `./add_music.sh <song>` muxes the song onto the existing video without re-rendering it.
  It trims the song to the video's length and fades it out over the last 3 s.
- `./add_music.sh <song> --fit [build.py args...]` re-renders with the slideshow re-timed
  to the song's length. Pass the same `--year/--service` args you used before.
- If the track has a silent or spoken intro, find where the music starts with
  `ffmpeg -i song -af silencedetect=n=-40dB:d=1 -f null -` and set `MUSIC_START=<seconds>`.

## Editing the look

All of it is in `build.py`:
- `QUIPS` are the starburst captions.
- `XFADES` is the transition pool.
- The `effects` dict in `effect_for` holds the per-segment motion (zoom in/out, pan,
  crash zoom, still), plus an occasional "deep-fried" saturation boost.
- The title, month, stats and end cards are built in `main()` with `add_card(...)`.
- Keep it tacky on purpose. That's the joke.

Ask the user what they think after the first render; people usually want to tone some
effects up or down.

## Privacy

`photos/`, `photos.tsv`, `batch.tsv`, `build/` and audio files are git-ignored. They show the
user's door and contain signed links from their email. Don't commit them or remove them
from `.gitignore` unless the user explicitly asks.
