# agy-image-creation

An agent skill that turns the [Antigravity CLI](https://github.com/google-gemini/antigravity-cli) (`agy`) into a **one-shot image generation and editing tool** — an image MCP server you drive from your agent, without a paid image API or a browser copy-paste loop.

Give the agent a four-word idea ("cyberpunk street", "steampunk airship"); it expands the prompt, calls `agy` exactly once, grabs the result, verifies it, and shows it. Give it a reference image and a change ("make this cyberpunk, keep the composition") and it does img2img.

## Why

Most setups either have no image tool at all, or the image API costs money. But if `agy` is installed and logged in, its image backend is already there. The catch is that `agy` behaves like an autonomous developer: left alone it inspects the result, starts "polish" passes and regenerates, turning a 30-second generation into a 13-minute run.

This skill enforces a strict one-shot contract and a watch-and-stop script:

- the prompt says `generate_image exactly once`, no polish, no regenerate, no verify, no saving;
- the script watches `agy`'s brain folder and kills `agy` the moment the new image stops growing;
- the agent copies/converts the file itself, verifies it, and stops.

Result: ~30–60 s for text-to-image, ~60–120 s for img2img, with the agent keeping control of files and retries.

## Install

```bash
npx skills add dethrandir/agy-image-creation
```

Or manually copy the `agy-image-creation` folder into your agent's skills directory (for OpenCode: `~/.config/opencode/skills/`).

## Requirements

- `agy` (Antigravity CLI) installed and logged in — check with `agy --version`
- `python3` with Pillow (`PIL`) for output validation/conversion
- A POSIX shell (`bash`), `find`, `date`

## Usage

Just ask, or invoke the skill directly:

```
/agy-image-creation a steampunk airship over Victorian London at sunset
/agy-image-creation make this image cyberpunk, keep the same street and framing
```

The skill loads its own instructions. If you want to run the backend by hand:

```bash
bash scripts/agy-image.sh \
  "Call generate_image exactly once. Subject: ... . No text, no watermark. Do not polish, do not regenerate, do not verify. After the call reply with only the image path." \
  "/absolute/path/output.png" \
  240
```

It prints one JSON line:

```json
{"status":"ok","target":"/abs/output.png","source":"/home/you/.gemini/antigravity-cli/brain/.../img.jpg","dimensions":"1152x864","elapsed":100,"attempts":1}
```

## img2img

Reference the image by absolute path and list what must stay:

```
Call generate_image exactly once, using /abs/reference.png as the input reference image.
Preserve: composition, framing, subject identity, layout, light direction.
Change: <only what the user asked>.
Same aspect ratio as the reference. No readable text, no watermark.
Do not polish, do not regenerate, do not verify, do not save.
After the single call reply with only the image path.
```

The agent reads the reference first so the Preserve list reflects what is actually in the image, then compares the output against it before presenting.

## Timing and capacity

| Flow | Typical |
|---|---|
| Text-to-image | 30–60 s |
| img2img | 60–120 s |
| `HTTP 503 No capacity available for model gemini-nano-banana-3` | `agy` retries internally; add 10–60 s |

503 is server-side capacity on the image model, not your connection. A run that passes ~3 minutes without a new file is treated as a capacity stall and reported, not waited on forever.

## Security note

The script runs `agy --dangerously-skip-permissions` in print mode. That flag auto-approves `agy`'s `generate_image` tool so the flow is non-interactive; it is scoped to a prompt that asks for one image call. Review the prompt contract before adapting it to other tools.

## Files

- `SKILL.md` — the skill instructions: one-shot contract, img2img, verification, timing
- `scripts/agy-image.sh` — watch-and-stop runner, output copy/conversion, validation, one retry

## License

MIT — see [LICENSE](LICENSE).
