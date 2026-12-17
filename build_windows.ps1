$ErrorActionPreference = 'Stop'

$SearchStarts = @(
  $PSScriptRoot,
  (Get-Location).Path
) | Select-Object -Unique
$ProjectRoot = $null

foreach ($start in $SearchStarts) {
  $candidate = Get-Item -LiteralPath $start -ErrorAction SilentlyContinue
  while ($null -ne $candidate) {
    $hasFlutterProject = Test-Path (Join-Path $candidate.FullName 'flutter_app\pubspec.yaml')
    $hasWindowsRunner = Test-Path (Join-Path $candidate.FullName 'flutter_app\windows\CMakeLists.txt')
    if ($hasFlutterProject -and $hasWindowsRunner) {
      $ProjectRoot = $candidate.FullName
      break
    }
    $candidate = $candidate.Parent
  }
  if ($ProjectRoot) { break }
}

if (-not $ProjectRoot) {
  Write-Host 'Could not locate the Zirtech project. Expected flutter_app\pubspec.yaml and flutter_app\windows\CMakeLists.txt under the script directory or current directory.'
  Write-Host 'Current directory contents:'
  Get-ChildItem -Force | Format-Table Name, Mode
  throw 'The repository checkout is missing the Flutter project source. Commit/extract the full Zirtech source beside .github, then rerun the build.'
}

$AppDir = Join-Path $ProjectRoot 'flutter_app'
$DistDir = Join-Path $ProjectRoot 'dist'
$PackageDir = Join-Path $DistDir 'Zirtech_Scanner_Windows_v3.18'
$ZipPath = Join-Path $DistDir 'Zirtech_Scanner_Windows_v3.18.zip'

if (-not (Get-Command flutter -ErrorAction SilentlyContinue)) {
  throw 'Flutter is not on PATH. Install Flutter for Windows and run flutter doctor -v.'
}

Push-Location $AppDir
try {
  flutter doctor -v
  flutter pub get
  if ($LASTEXITCODE -ne 0) { throw 'flutter pub get failed.' }
  flutter build windows --release
  if ($LASTEXITCODE -ne 0) { throw 'flutter build windows --release failed.' }
} finally {
  Pop-Location
}

$ReleaseDirCandidates = @(
  (Join-Path $AppDir 'build\windows\x64\runner\Release'),
  (Join-Path $AppDir 'build\windows\runner\Release')
)
$ReleaseDir = $ReleaseDirCandidates | Where-Object { Test-Path (Join-Path $_ 'zirtech_scanner.exe') } | Select-Object -First 1
if (-not $ReleaseDir) {
  throw 'Build completed but zirtech_scanner.exe was not found in the expected Flutter output folders.'
}

New-Item -ItemType Directory -Force -Path $DistDir | Out-Null
New-Item -ItemType Directory -Force -Path $PackageDir | Out-Null
Copy-Item -Path (Join-Path $ReleaseDir '*') -Destination $PackageDir -Recurse -Force
if (Test-Path $ZipPath) { Remove-Item $ZipPath -Force }
Compress-Archive -Path (Join-Path $PackageDir '*') -DestinationPath $ZipPath -Force
Write-Host "Windows app package: $PackageDir"
Write-Host "ZIP: $ZipPath"
