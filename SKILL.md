---
name: agy-image-creation
description: Use when the user invokes /agy-image-creation, asks to generate or edit an image with the agy CLI (Antigravity CLI), gives a short image concept to expand, requests img2img / restyling a reference image, or the environment has no native image generation tool or API. The bundled runner is Python and works on Windows, macOS and Linux.
---

# Agy Image Creation

## Overview

A one-shot image tool, not an agent project. The `agy` CLI is used as a thin backend: one `generate_image` call, then the agent takes the file and stops. This makes agy behave like an image MCP server — available even where no image tool or paid image API exists.

Core principle: **the agent owns the process, the prompt, and the files; agy only makes pixels.** Any follow-up work agy does on its own initiative (polish passes, regeneration, "verification", sanity fixes) is unwanted and must be prevented, because it multiplies wall time and changes an accepted image without consent.

Runs on Windows, macOS and Linux; the runner is `scripts/agy_image.py` (Python 3.9+ and Pillow), so nothing depends on GNU coreutils or `bash`.

## When to Use

- User invokes `/agy-image-creation`, or asks for an image via `agy` / Antigravity CLI
- User gives a short concept ("a cyberpunk street...") and expects the agent to do the rest
- User asks to edit, restyle, or transform a reference image (img2img)
- No native image generation tool or cheap image API is available, but `agy` is

When NOT to use: the user wants prompt text only (deliver the expanded prompt, do not run agy). If the user explicitly requests agy, use this flow even when another image tool exists — agy is the requested backend.

## Why this shape

- The user's usual alternative is: write a prompt, open a web image site, paste, download. Slow and manual.
- agy has an image backend behind its CLI. Driving it through one constrained print-mode turn turns it into a reusable local tool.
- Left unconstrained, agy acts like an autonomous developer: it inspects the result, starts "polish" passes, regenerates, converts files. Observed: a 30-second generation became a 13-minute run.
- So the contract below is strict on purpose. Not politeness — the tool must be a tool.

## The One-Shot Contract (what the prompt MUST say)

Every prompt sent to agy contains these, in this order:

1. `Call generate_image exactly once.`
2. **img2img only:** `Use the image at <ABSOLUTE_REFERENCE_PATH> as the input reference image.`
3. **img2img only:** `Preserve: <explicit list>` — composition, framing, subject identity, pose, layout, every element the user did not ask to change. Build this list after actually reading the reference image.
4. Subject and action; setting; composition/camera; medium and style; light, palette, mood, materials.
5. `Same aspect ratio as the reference` (img2img), or an explicit ratio/orientation (e.g. `16:9 landscape`, `4:3 landscape`) for text-to-image.
6. `No readable text, no watermark` unless the user wants them.
7. `Do not polish, do not regenerate, do not verify, do not save, convert, or copy any file. After the single call, reply with only the image path.`

**Never ask agy to save to a workspace path.** That request is what makes it take extra file-management steps, and those steps are where the polish pass starts. agy returns the generated file from its own brain folder; the agent copies it. This split is the point: agy makes pixels, we own files.

### Expanding short prompts

The user may give four words. The agent fills every slot: composition, camera, medium, light, palette, materials, aspect ratio. Report the chosen style and any assumption in the final reply. Never forward a short idea verbatim — an underspecified prompt makes agy fill the gaps randomly, and the user needs a second generation.

Write the prompt to agy in English even when the user speaks Turkish; reply in the user's language.

### Style modules (optional, never default)

Apply only when the user asks for that style; styles belong in slots 4–5, not in this skill.

- **Oil painting, anti-AI-slop:** traditional oil on canvas — visible canvas weave, rough visible brushstrokes and impasto, matte aged varnish, slightly cracked paint, imperfect hand-painted edges, muted earthy palette (ochre, umber, dusty grey, gaslight amber), soft chiaroscuro, atmospheric fog; not glossy digital rendering, not smooth CGI, not over-sharpened AI detail; no watermark, no text.

## Using the bundled script

The script runs agy in the background, watches agy's brain folder for the new image, kills agy (and anything it spawned) the moment the file stops growing, and copies/converts it to the target path. This is what keeps runs short: generation lands in ~30–90 s and the agent's post-generation turns are cut off.

Run it from this skill's directory (the loading message prints the base directory). It is one Python file on every platform — use whichever interpreter exists:

```bash
# macOS, Linux, WSL
python3 scripts/agy_image.py \
  "<one-shot contract prompt>" \
  "/absolute/path/output.png" \
  240
```

```bat
REM Windows, cmd or PowerShell — absolute path with a drive letter
py -3 scripts\agy_image.py "<one-shot contract prompt>" "C:\Users\you\Pictures\output.png" 240
```

`bash scripts/agy-image.sh <prompt> <target> [timeout]` still works on macOS/Linux as a wrapper for existing setups.

It prints one JSON line:

```json
{"status":"ok","target":"...","source":"...","dimensions":"1152x864","elapsed":100,"attempts":1}
```

Exit code is non-zero on failure; the JSON then carries `error` and `agy_tail`, plus `hint` when the backend reported 503/capacity. The script handles: absolute-path check, image-format normalization to the target extension, decode validation with retry while the file flushes, one automatic retry when agy produced nothing usable, creating missing output directories, and a hard wall-clock stop at timeout+15 s across attempts.

The brain folder is `~/.gemini/antigravity-cli/brain` on macOS/Linux and `%USERPROFILE%\.gemini\antigravity-cli\brain` on Windows, resolved with `pathlib.Path.home()`. If `agy` keeps it elsewhere (portable install, custom `--settings`, WSL drive), set `AGY_BRAIN_DIR` to the real path.

## Implementation

### 1. Preflight

```bash
agy --version
```

If agy is missing or not logged in, do not claim an image: deliver the expanded prompt text and suggest `agy login`. `agy agents` printing nothing is normal here. Windows: `where agy` instead of `which agy`; the runner reports a clear error if `agy` is not on `PATH`.

### 2. Mode and output path

- **Text-to-image:** skip reference slots.
- **img2img:** resolve the reference to an absolute path, verify it exists (`ls -lh` / `dir`, `file` / an image read), and read it before writing the Preserve list. If no accessible file exists, ask for the path. Output goes to a NEW path unless the user explicitly says to overwrite that exact file.

### 3. Build the contract prompt and run the script

Use the script above; timeout 240–300 s. If the script is unavailable, run agy directly in the background and replicate its watch-and-stop behavior — do not fall back to plain `agy --print` with a save-to-path instruction, which reintroduces polish passes.

### 4. Verify before showing

```bash
ls -lh "<ABS_OUT>"      # Windows: dir "<ABS_OUT>"
file "<ABS_OUT>"        # no `file` on Windows: use the script's `dimensions`
```

Read the output image. For img2img, compare with the reference: every Preserve item present, every requested change visible, aspect ratio as requested. On an unrelated regeneration or wrong aspect, retry once with a strengthened prompt naming the reference path; if it still misses, report the limitation honestly instead of presenting it as a success. Dimensions always come from decoding the file (`file`, or the `dimensions` field — the runner measures it with Pillow), never from agy's text.

### 5. Show and report

Render with `openchamber_render`: one HTML page, one `<img src="<ABS_OUT>">` at full width. Then report only what the page does not show: absolute output path, verified dimensions and size, elapsed seconds (from the script JSON), assumptions (style, aspect), and for img2img what was preserved vs changed. Offer a variant.

## Expected timing

- Text-to-image: roughly 30–60 s.
- img2img: roughly 60–120 s. Slower when agy's backend reports `HTTP 503 No capacity available for model gemini-nano-banana-3` and retries internally; this is server capacity, not connectivity, and agy handles the retry itself.
- If a run passes ~3 minutes with no new image in the brain folder, treat it as a capacity stall; the script's timeout then reports it. Do not silently wait indefinitely.

## Common Mistakes

| Mistake | Fix |
|---|---|
| Letting agy "polish" or regenerate | Contract line 7; the script kills agy once the image is written |
| Asking agy to save/convert into the workspace | Never ask; copy from the brain path ourselves |
| Forwarding the user's short idea verbatim | Fill all contract slots first |
| One session's style (steampunk/oil) as default | Style comes only from the user; otherwise choose and report it |
| Overwriting the reference on an edit | New output path unless explicitly requested |
| Edit prompt with no Preserve list | Read the reference, list what stays |
| `--effort none` | Invalid for the default model; use `low` or omit |
| `--print-timeout 300` | Needs a unit: `300s` |
| Trusting agy's success text | Verify by decoding the file + reading the image |
| Reporting dimensions from agy's text | Use `file`, or the runner's `dimensions` (Pillow-measured) |
| Showing only a markdown file link | Render with `openchamber_render` |
| `bash scripts/agy-image.sh` on Windows | `bash` is not guaranteed there; run `agy_image.py` with `py -3` or `python` |
| POSIX-only paths (`/tmp/out.png`) on Windows | Use a real drive path such as `C:\Users\you\Pictures\out.png` |
| `python3` missing on Windows | The launcher is `py -3` (or `python`), not `python3` |
| Trusting JSON from an older script version | Older builds printed unescaped Windows paths; this one uses a JSON encoder |
