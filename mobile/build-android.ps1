$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (!$env:RECALL_URL -or $env:RECALL_URL -notmatch '^https://') { throw 'Set RECALL_URL to your HTTPS origin' }
if (!$env:RECALL_KEYS -or !(Test-Path (Join-Path $env:RECALL_KEYS 'student.p12')) -or !(Test-Path (Join-Path $env:RECALL_KEYS 'pass'))) { throw 'Set RECALL_KEYS to your signing directory outside the repository' }
flutter pub get
if ($LASTEXITCODE) { exit $LASTEXITCODE }
flutter build apk --release "--dart-define=RECALL_URL=$env:RECALL_URL"
exit $LASTEXITCODE
