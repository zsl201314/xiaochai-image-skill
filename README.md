# Xiaochai Image skill · 小柴生图技能

Give your AI coding agent (Claude Code, Codex, OpenClaw, Cursor and others that read
`SKILL.md`) the ability to **draw, edit, animate and voice**: ask for "a 4K hero image for
the landing page" or "a 10-second product video" and the agent generates it through the
[Xiaochai Image API](https://rainbowchaii.com/open/) and saves the file straight into your
project.

- 60+ image models: GPT Image 2.x, Nano Banana 3 (up to 8K), Seedream 5.5, Midjourney V9, Qwen Image
- 70+ video models: Veo, Seedance, MiniMax H3, Muse and more
- Speech, voice clone, music and sound effects
- **5 free GPT images for new accounts** (`gpt-image-2.6-lite` / `gpt-image-2.5-lite`), then pay per use; failed jobs refunded automatically
- One Python file, standard library only, no SDK to install

给 AI 编程助手加上画图、改图、做视频、配音的能力。在 Claude Code 等工具里直接说「给首页做一张 4K 大图」「把这张产品图做成 10 秒视频」，助手会调用小柴生图 API 生成并保存到你的项目里。新注册送 5 张 GPT 低价组免费图，之后按次计费，价格实时读取，失败自动退款。

| Text to image | Edit with a reference |
|---|---|
| ![text to image](examples/text-to-image.png) | ![edit](examples/edit.png) |
| `gpt-image-2.6-lite`, 28 s | same model, `--ref` the left image: "change the background to a sunset" |

## Install · 安装

```bash
git clone https://github.com/zsl201314/xiaochai-image-skill
cp -R xiaochai-image-skill/xiaochai-image ~/.claude/skills/        # Claude Code
# Codex / other agents: copy the xiaochai-image folder into that agent's skills directory
```

## Get a key · 获取密钥

1. Sign up at **https://rainbowchaii.com/open/** and create an API key (`sk-xc-...`). The 5 free images need no recharge.
   注册后在控制台创建密钥，送的 5 张不用充值就能用。收不到验证码请看垃圾箱。
2. Save it (stored in `~/.config/xiaochai/key`, permission 600). **Nothing appears on screen while you paste - that is normal, just press Enter.**
   粘贴密钥时屏幕上不显示任何字，这是正常的，直接按回车。

```bash
python3 ~/.claude/skills/xiaochai-image/scripts/xiaochai.py login
```

or `export XIAOCHAI_API_KEY=sk-xc-...`.

## Use · 使用

Just ask your agent. Or run the script yourself:

```bash
S=~/.claude/skills/xiaochai-image/scripts/xiaochai.py
python3 $S models --type image                       # live model list and prices
python3 $S image -m gpt-image-2.6-lite -p "a shiba astronaut, flat vector" --size 1024x1024
python3 $S image -m nano-banana-3 -p "change the background to a beach" --ref photo.jpg
python3 $S video -m <video-model> -p "shiba running on the beach" --seconds 5 --aspect 16:9
python3 $S audio -m doubao-tts-2.0 -p "Hello and welcome" --voice en_female_dacey_uranus_bigtts
python3 $S balance
```

Files go to `./xiaochai-output/` unless you pass `-o`.

## Notes

- The API is OpenAI-compatible (`base_url https://api-hk.rainbowchaii.com/api/canvas/v1`),
  so the same key also works in any OpenAI SDK. Override with `XIAOCHAI_BASE_URL`.
- Content that is illegal, sexual content involving minors, or non-consensual imagery of real
  people is refused.
- Docs: https://rainbowchaii.com/open/#guide

License: MIT
