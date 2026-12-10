# agy-image-creation

An agent skill that turns the [Antigravity CLI](https://github.com/google-gemini/antigravity-cli) (`agy`) into a **one-shot image generation and editing tool** — an image MCP server you drive from your agent, without a paid image API or a browser copy-paste loop.

Give the agent a four-word idea ("cyberpunk street", "steampunk airship"); it expands the prompt, calls `agy` exactly once, grabs the result, verifies it, and shows it. Give it a reference image and a change ("make this cyberpunk, keep the composition") and it does img2img.

Works on **Windows, macOS and Linux**.

## Why

Most setups either have no image tool at all, or the image API costs money. But if `agy` is installed and logged in, its image backend is already there. The catch is that `agy` behaves like an autonomous developer: left alone it inspects the result, starts "polish" passes and regenerates, turning a 30-second generation into a 13-minute run.

This skill enforces a strict one-shot contract and a watch-and-stop script:

- the prompt says `generate_image exactly once`, no polish, no regenerate, no verify, no saving;
- the script watches `agy`'s brain folder and kills `agy` — and anything it spawned — the moment the new image stops growing;
- the agent copies/converts the file itself, verifies it, and stops.

Result: ~30–60 s for text-to-image, ~60–120 s for img2img, with the agent keeping control of files and retries.

## Requirements

| | |
|---|---|
| `agy` | installed, logged in, on `PATH` — check with `agy --version` (Windows: `agy.exe`) |
| Python | 3.9+ with [Pillow](https://pypi.org/project/pillow/): `python3 -m pip install pillow` (Windows: `py -3 -m pip install pillow`) |
| Shell | none required for the runner; `bash` is only used by the POSIX wrapper |

No `find`, `date`, `mktemp` or GNU coreutils needed — the runner is pure Python, so macOS's BSD userland and Windows are fine.

## Install

```bash
npx skills add dethrandir/agy-image-creation -g -a opencode
```

`-g` installs at user level (without it the skill lands in the *current folder* and only exists there), and `-a opencode` links it into `~/.config/opencode/skills/`. Use `-a '*'` to link every detected agent, or drop `-a` and pick from the prompt.

Manual install — copy this folder to `~/.config/opencode/skills/agy-image-creation/` (Windows: `%USERPROFILE%\.config\opencode\skills\agy-image-creation\`). The skill ID is the **directory name**, so the folder must be called `agy-image-creation`.

Optional — the `/agy-image-creation` slash command. Commands are installed separately from skills (details in [Why `/agy-image-creation` never shows up](#why-agy-image-creation-never-shows-up)):

```bash
mkdir -p ~/.config/opencode/commands
cp commands/agy-image-creation.md ~/.config/opencode/commands/
```

## Usage

OpenCode loads skills by ID, and a skill also arrives on its own when a request matches its description:

```
a steampunk airship over Victorian London at sunset
```

With the command file installed, `/agy-image-creation …` is the explicit shortcut:

The skill loads its own instructions. To run the backend by hand:

```bash
# macOS / Linux / WSL
bash scripts/agy-image.sh \
  "Call generate_image exactly once. Subject: ... . No text, no watermark. Do not polish, do not regenerate, do not verify. After the call reply with only the image path." \
  "/absolute/path/output.png" \
  240

# or the same runner directly, on any OS
python3 scripts/agy_image.py "<prompt>" "/absolute/path/output.png" 240
```

On Windows use the Python entry point, from `cmd` or PowerShell:

```bat
py -3 scripts\agy_image.py "<prompt>" "C:\Users\you\Pictures\out.png" 240
```

It prints one JSON line:

```json
{"status":"ok","target":"/abs/output.png","source":"/home/you/.gemini/antigravity-cli/brain/.../img.jpg","dimensions":"1152x864","elapsed":100,"attempts":1}
```

Windows targets come back as `"C:\\Users\\you\\Pictures\\out.png"` — valid JSON, because the runner serialises with a JSON encoder instead of `printf`.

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

## Platform notes

| | Linux | macOS | Windows |
|---|---|---|---|
| Runner | `agy_image.py` (via `agy-image.sh`) | same | `agy_image.py` |
| Brain folder | `~/.gemini/antigravity-cli/brain` | same | `%USERPROFILE%\.gemini\antigravity-cli\brain` |
| Stop | `SIGTERM`/`SIGKILL` to the process group | same | `taskkill /F /T` |
| Python | `python3` | `python3` | `py -3` or `python` |

- The brain folder is resolved with `pathlib.Path.home()`, so `%USERPROFILE%` is honoured even when `HOME` is unset. Override it with `AGY_BRAIN_DIR` if `agy` keeps its brain elsewhere (WSL, portable installs, custom `--settings`).
- Paths and prompts are passed as an argument list, never through a shell, so spaces, quotes, `%`, `$` and non-ASCII names are safe on every platform.
- Missing output directories are created.
- The runner kills the whole process tree, not just `agy`: on Windows `taskkill /T`, elsewhere the process group. Leftover `agy` processes were the reason a "finished" run kept burning CPU.

## Timing and capacity

| Flow | Typical |
|---|---|
| Text-to-image | 30–60 s |
| img2img | 60–120 s |
| `HTTP 503 No capacity available for model gemini-nano-banana-3` | `agy` retries internally; add 10–60 s |

503 is server-side capacity on the image model, not your connection. A run that passes ~3 minutes without a new file is treated as a capacity stall and reported, not waited on forever; the error JSON then carries `"hint"`.

## Why `/agy-image-creation` never shows up

A skill is **not** a slash command. The `/` palette in OpenCode and OpenChamber lists **commands** only — the Markdown files in `~/.config/opencode/commands/` (badge `USER`) and `.opencode/commands/` (badge `PROJECT`). A skill is just the instruction payload the agent loads; it has no entry of its own.

That is why a skill that installs "as a skill" can be perfectly loaded and still be missing from `/` after any number of restarts: nothing was ever registered there. Skills that do appear under `/` — `impeccable`, for example — ship a six-line command file next to the skill:

```md
---
description: "…"
---
Call skill({ name: "impeccable" }) and follow its … sections to handle $ARGUMENTS.
```

`npx skills add` copies skills, not commands, so this repository needs one extra step:

```bash
mkdir -p ~/.config/opencode/commands
cp commands/agy-image-creation.md ~/.config/opencode/commands/
```

```bat
REM Windows
mkdir "%USERPROFILE%\.config\opencode\commands" 2>nul
copy commands\agy-image-creation.md "%USERPROFILE%\.config\opencode\commands\"
```

Then `opencode reload` (or restart), and `/agy-image-creation a steampunk airship …` is in the palette. The list is rebuilt asynchronously after a reload — give it a few seconds, and check it with:

```bash
opencode api GET /api/command
```

The command file is a three-line wrapper, so the skill keeps working on its own too: the agent loads it whenever a request matches its description, and `/agy-image-creation` is just the explicit shortcut.

Two other things worth checking if it still does not appear:

- **The name.** The skill and the command are both `agy-image-creation`. `agy-image-generation` does not exist anywhere.
- **Where it was installed.** Without `-g`, `npx skills add` installs into the *current project* (`.claude/skills/` / `.opencode/skills/`), so it only exists in that folder; without `-a opencode` it may be linked only for a different agent. Both are silent. The skill is a file, so look at it: `ls ~/.config/opencode/skills/agy-image-creation/SKILL.md`.

## Security note

The script runs `agy --dangerously-skip-permissions` in print mode. That flag auto-approves `agy`'s `generate_image` tool so the flow is non-interactive; it is scoped to a prompt that asks for one image call. Review the prompt contract before adapting it to other tools.

## Files

- `SKILL.md` — the skill instructions: one-shot contract, img2img, verification, timing
- `scripts/agy_image.py` — cross-platform watch-and-stop runner, output copy/conversion, validation, one retry
- `scripts/agy-image.sh` — POSIX wrapper kept for existing setups; calls `agy_image.py`
- `commands/agy-image-creation.md` — optional OpenCode slash command that loads the skill
- `tests/test_runner.py` — smoke tests against a fake `agy`: `python3 -m unittest discover -s tests -v`

## License

MIT — see [LICENSE](LICENSE).
