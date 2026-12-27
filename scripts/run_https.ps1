param(
    [int]$Port = 8443
)

$root = Split-Path -Parent $PSScriptRoot
$cert = Join-Path $root 'certs\localhost.crt'
$key = Join-Path $root 'certs\localhost.key'
if (!(Test-Path $cert) -or !(Test-Path $key)) {
    python (Join-Path $root 'scripts\create_local_tls_cert.py')
}
python -m uvicorn app.main:app --host 127.0.0.1 --port $Port --ssl-certfile $cert --ssl-keyfile $key
