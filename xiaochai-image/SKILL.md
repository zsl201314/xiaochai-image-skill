---
name: xiaochai-image
description: Generate and edit images, make short videos, and produce speech, voice-over or music through the Xiaochai Image API (rainbowchaii.com/open), then save the files into the user's project. 60+ image models (GPT Image 2.x, Nano Banana 3 up to 8K, Seedream 5.5, Midjourney V9, Qwen Image), 70+ video models (Veo, Seedance, MiniMax H3, Muse) and TTS/music models, billed per use with live prices. Use when the user asks to create, draw, render or edit a picture, icon, banner, cover, poster, mockup, illustration or product shot, to turn an image into a video, or to generate narration, a voice-over, a song or a sound effect; also for 生图、画图、改图、做海报、做封面、生成视频、配音、朗读、写歌、音效. Requires a Xiaochai API key (sk-xc-).
---

# Xiaochai Image API

One API key for image, video and audio generation. Everything goes through
`scripts/xiaochai.py` (Python 3.8+, standard library only). Run it with the absolute
path of this skill's folder, e.g. `python3 <skill-dir>/scripts/xiaochai.py ...`.

Each call costs the user real money from their Xiaochai balance (failed jobs are
refunded automatically). Be deliberate: one good request beats five guesses.

## 1. Key setup (first use only)

Check with `python3 <skill-dir>/scripts/xiaochai.py balance`.

New accounts get **5 free images** with `gpt-image-2.6-lite` or `gpt-image-2.5-lite`
(one image per request, `-n 1`); `balance` shows how many are left. Use these models
first while free images remain, and tell the user the image was free.

If it says there is no key:
1. Tell the user to sign up / log in at https://rainbowchaii.com/open/ and create an API
   key in the console (keys start with `sk-xc-`). The 5 free images work without
   recharging; recharge for more. Verification e-mails
   sometimes land in the spam folder.
2. Ask them to run this in their own terminal (the key is typed hidden and saved to
   `~/.config/xiaochai/key` with permission 600). Warn them that nothing appears on
   screen while pasting, which is normal, and they just press Enter:
   `python3 <skill-dir>/scripts/xiaochai.py login`
   Alternatively they can set the environment variable `XIAOCHAI_API_KEY`.

Never ask the user to paste the key into the chat, never print it, never write it into
project files or commit it.

## 2. Pick a model

Prices and availability change, so read them live instead of guessing:

```bash
python3 <skill-dir>/scripts/xiaochai.py models --type image        # or video / audio
python3 <skill-dir>/scripts/xiaochai.py models --type image --q banana
```

Good defaults (check the live list if one is unavailable):

| Need | Model | Notes |
|---|---|---|
| Everyday images, UI assets, illustrations, text in images | `gpt-image-2.6-lite` | cheapest GPT tier, supports reference images |
| Same, slightly cheaper | `gpt-image-2.5-lite` | |
| Native 4K | `gpt-image-2.6-flare-4k` | |
| Editing an existing picture, keeping people/products consistent | `nano-banana-3` | strong at edits, up to 4K |
| Huge poster / print (about 10880x6120) | `nano-banana-3-8k` | URL result only |
| Artistic look, 4 variations | `midjourney-v9-line2` | text-to-image only, 3-8 min |
| Fast drafts | `qwen-image-2.1-fast` | own GPU, may queue |

Video and audio: list with `--type video` / `--type audio` and read each model's
description for duration, aspect ratios, reference limits and voices. Video models
show their price per second or per clip; mention the total to the user before
submitting anything that costs more than about CNY 1.

## 3. Generate

Images (saved to `./xiaochai-output/` unless `-o` is given):

```bash
python3 <skill-dir>/scripts/xiaochai.py image -m gpt-image-2.6-lite \
  -p "Flat vector hero illustration of a shiba inu coding at night, purple and teal palette" \
  --size 1536x1024 -o assets/images --name hero
```

- `--size`: `1024x1024`, `1536x1024` (landscape), `1024x1536` (portrait); some models
  accept `2048x2048` or `3840x2160`. If a size is rejected, retry with a standard one.
- `-n 2..4` for variations (each image is billed).
- Edit / use references: add `--ref path/or/url [more ...]` (GPT models up to 16
  images, own-GPU models up to 3). Describe exactly what to change and what to keep.

Video (asynchronous; the script waits and downloads, usually 2-15 minutes):

```bash
python3 <skill-dir>/scripts/xiaochai.py video -m <video-model> \
  -p "A shiba runs along the beach at sunset, slow tracking shot" \
  --seconds 5 --aspect 16:9 --ref first-frame.png -o assets/video
```

Use `--no-wait` for long jobs and later `get video_xxx` to download.

Speech, music, sound effects:

```bash
python3 <skill-dir>/scripts/xiaochai.py audio -m doubao-tts-2.0 \
  -p "Welcome to our app." --voice en_female_dacey_uranus_bigtts \
  --instructions "warm and friendly" -o assets/audio --name welcome
python3 <skill-dir>/scripts/xiaochai.py audio -m suno-v6 -p "lofi beat for a coding stream" --set instrumental=true
```

Voice-clone models need `--ref voice-sample.wav --set voice_consent=true`; only do this
when the user confirms they have the speaker's permission.

## 4. After generating

- Tell the user the saved file paths and roughly what it cost (price per unit x count).
  Look at generated images yourself before wiring them into code; regenerate only if
  something is clearly wrong.
- If the connection drops, the server keeps working: the script polls the task id
  automatically, and `get <task-id | video_xxx | audio_xxx>` fetches it later without
  paying again. Result links expire (images 3 days, video 5 days), files are already
  saved locally.
- Add `--json` to any command for machine-readable output.

## Errors

| Code | Meaning | What to do |
|---|---|---|
| 401 | invalid key | run `login` again |
| 402 | balance or key quota too low | ask the user to recharge at rainbowchaii.com/open |
| 403 | key disabled, expired or not allowed for this model | pick another model or check the key in the console |
| 429 | too many parallel jobs (not charged) | wait a little, retry |
| 503 | model temporarily unavailable | switch to another model of the same family |
| 400 with a content message | prompt or image rejected by moderation (not charged) | rephrase; do not try to evade moderation |

Content rules: no sexual content involving minors, no illegal content, no impersonation
or non-consensual imagery of real people. Requests like that are rejected and must not
be retried with workarounds.
