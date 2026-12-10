# Installs the agy-image-creation skill and its /agy-image-creation command.
# Re-run it to update.
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$home_dir = if ($HOME) { $HOME } else { $env:USERPROFILE }
$config = Join-Path $home_dir ".config\opencode"
$skill = Join-Path $config "skills\agy-image-creation"
$commands = Join-Path $config "commands"

New-Item -ItemType Directory -Force -Path (Join-Path $skill "scripts") | Out-Null
New-Item -ItemType Directory -Force -Path $commands | Out-Null
Copy-Item -Force (Join-Path $root "SKILL.md") (Join-Path $skill "SKILL.md")
Copy-Item -Force (Join-Path $root "scripts\agy_image.py") (Join-Path $skill "scripts\agy_image.py")
Copy-Item -Force (Join-Path $root "scripts\agy-image.sh") (Join-Path $skill "scripts\agy-image.sh")
Copy-Item -Force (Join-Path $root "commands\agy-image-creation.md") (Join-Path $commands "agy-image-creation.md")

Write-Host "Installed /agy-image-creation"

if (-not (Get-Command agy -ErrorAction SilentlyContinue)) {
    Write-Host "  ! agy is not on PATH - install it and run: agy login"
}
$python = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } elseif (Get-Command python -ErrorAction SilentlyContinue) { "python" } else { $null }
if ($python) {
    & $python -c "import PIL" *> $null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "  ! Pillow is missing - run: $python -m pip install pillow"
    }
} else {
    Write-Host "  ! Python is not on PATH - install Python 3.9+"
}

Write-Host "Restart OpenCode to pick it up."
