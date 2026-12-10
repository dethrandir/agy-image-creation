# Installs the agy-image-creation skill and its /agy-image-creation command.
# Re-run it to update.
#
#   irm https://raw.githubusercontent.com/dethrandir/agy-image-creation/main/install.ps1 | iex
#
# Run from a checkout, it installs that checkout; piped, it downloads the repo.
$ErrorActionPreference = "Stop"

$repo = "dethrandir/agy-image-creation"
$branch = if ($env:AGY_IMAGE_BRANCH) { $env:AGY_IMAGE_BRANCH } else { "main" }
$root = $PSScriptRoot

if (-not $root -or -not (Test-Path (Join-Path $root "SKILL.md"))) {
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ("agy-image-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    $zip = Join-Path $tmp "src.zip"
    Write-Host "Downloading $repo ($branch)..."
    [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
    (New-Object Net.WebClient).DownloadFile("https://codeload.github.com/$repo/zip/refs/heads/$branch", $zip)
    Expand-Archive -LiteralPath $zip -DestinationPath $tmp -Force
    $root = (Get-ChildItem -Path $tmp -Directory)[0].FullName
}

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
