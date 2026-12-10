# agy-image-creation

Turn the [Antigravity CLI](https://github.com/google-gemini/antigravity-cli) (`agy`) into a one-shot image generator and editor for your agent. No paid image API, no browser copy-paste loop. Windows, macOS and Linux.

Give it four words — it writes the prompt, calls `agy` once, grabs the file, checks it and shows it. Give it a picture and a change and it does img2img.

## Install

```bash
curl -fsSL https://raw.githubusercontent.com/dethrandir/agy-image-creation/main/install.sh | bash
```

No `curl`? Same line with `wget`:

```bash
wget -qO- https://raw.githubusercontent.com/dethrandir/agy-image-creation/main/install.sh | bash
```

Windows, PowerShell:

```powershell
irm https://raw.githubusercontent.com/dethrandir/agy-image-creation/main/install.ps1 | iex
```

It installs everything, warns about a missing `agy` or Pillow, and re-running it updates. Then restart OpenCode and run:

```
/agy-image-creation a steampunk airship over Victorian London at sunset
```

## What it needs

- `agy` installed and logged in — `agy --version`
- Python 3.9+ with [Pillow](https://pypi.org/project/pillow/): `python3 -m pip install pillow`

## Why it stays fast

`agy` on its own behaves like an autonomous developer: it inspects its own result, starts "polish" passes and regenerates, turning a 30-second image into a 13-minute run. This skill refuses that:

- the prompt demands exactly one `generate_image` call — no polish, no verify, no saving;
- the runner watches `agy`'s brain folder and stops it (and everything it spawned) the second the new file stops growing;
- the agent copies and verifies the image itself, then stops.

## img2img

Reference the image by absolute path and say what must stay:

```
/agy-image-creation make this cyberpunk, keep the composition
```

It reads the reference first, so the "preserve" list is built from what is actually in the picture, and it compares the result against the reference before showing it.

## Timing

| Flow | Typical |
|---|---|
| Text-to-image | 30–60 s |
| img2img | 60–120 s |
| `HTTP 503 No capacity available` | server-side capacity, not your connection — retry in 10–60 s |

A run with no new image after ~3 minutes is reported as a capacity stall instead of being waited on.

## Security note

The runner calls `agy --dangerously-skip-permissions` in print mode, which auto-approves `agy`'s `generate_image` tool so nothing prompts mid-run. It is scoped to a prompt that asks for a single image call; review the prompt contract before pointing it at other tools.

## Files

- `SKILL.md` — the instructions: one-shot contract, img2img, verification
- `scripts/agy_image.py` — the runner: watch-and-stop, copy, convert, validate, one retry
- `install.sh` / `install.ps1` — installs the skill and the `/agy-image-creation` command
- `tests/test_runner.py` — `python3 -m unittest discover -s tests -v`

## License

MIT — see [LICENSE](LICENSE).
