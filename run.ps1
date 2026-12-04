$ErrorActionPreference = "Stop"

docker build -t yubi-voice-safety-auditor .
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

docker run --rm yubi-voice-safety-auditor
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
