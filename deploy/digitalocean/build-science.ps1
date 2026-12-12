param(
    [string]$Python = 'python',
    [Parameter(Mandatory=$true)][string]$GameAssets
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Push-Location $repo
try {
    & $Python -m PyInstaller --noconfirm --clean --onedir --name CivScience `
        --distpath build/science-deploy/dist --workpath build/science-deploy/work `
        --specpath build/science-deploy --paths $repo `
        --add-data "$repo/glyphs.json;." --add-data "$repo/scene_text_glyphs.json;." `
        --add-data "$repo/quiz_data.json;." --add-data "$repo/quiz_pics;quiz_pics" `
        --add-data "$GameAssets/ARCH.PIC;scene_assets" `
        --exclude-module tkinter --exclude-module pygame civ_eval/pilot.py
    if ($LASTEXITCODE -ne 0) { throw 'Science player build failed' }
    & ./build/science-deploy/dist/CivScience/CivScience.exe --check
    if ($LASTEXITCODE -ne 0) { throw 'Science player self-check failed' }
    tar -czf build/science-deploy/CivScience.tar.gz -C build/science-deploy/dist CivScience
    if ($LASTEXITCODE -ne 0) { throw 'Science player archive failed' }
    Get-FileHash build/science-deploy/CivScience.tar.gz -Algorithm SHA256
} finally { Pop-Location }
