$ErrorActionPreference = "Stop"

$version = python -c "import sys; sys.path.insert(0, 'src'); from app_metadata import __version__; print(__version__)"
if ($LASTEXITCODE -ne 0) {
    throw "Unable to read the application version."
}

$outputDirectory = "dist\windows"
$archivePath = "dist\umani-windows-v$version.zip"
$checksumsPath = "dist\SHA256SUMS.txt"
$fileVersion = "$version.0"

& flet pack src\main.py `
    --name umani `
    --product-name umAnI `
    --file-description "umAnI farmer, buyer, and admin portals" `
    --product-version $version `
    --file-version $fileVersion `
    --add-data "src\assets:assets" `
    --distpath $outputDirectory `
    --yes
if ($LASTEXITCODE -ne 0) {
    throw "The Windows standalone build failed."
}

$executablePath = Join-Path $outputDirectory "umani.exe"
if (-not (Test-Path $executablePath)) {
    throw "Flet completed without creating the expected Windows executable."
}

Compress-Archive -Path $executablePath -DestinationPath $archivePath -Force
if ($LASTEXITCODE -ne 0) {
    throw "Unable to create the Windows distribution archive."
}

$hash = (Get-FileHash -Path $archivePath -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  $(Split-Path -Leaf $archivePath)" | Set-Content -Path $checksumsPath -Encoding ascii
Write-Output "Package: $archivePath"
Write-Output "SHA-256: $checksumsPath"
