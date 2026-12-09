# Envoltorio Windows de convertir.py. Uso:
#   .\convertir.ps1 --entrada C:\fuentes --salida C:\convertidos [--dry-run] [--timeout 600]
# Variables opcionales: FORMS_INSTANCE, LX_FRMF2XML, LX_FRMCMP, LX_RWCONVERTER, LX_RW_USERID.
# SUPUESTO: no probado en Windows (sin máquina Windows con Forms disponible).
$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "convertir.py"
if (Get-Command py -ErrorAction SilentlyContinue) {
    & py -3 $script @args
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    & python $script @args
} else {
    Write-Error "Se necesita Python 3.6 o superior."
    exit 2
}
exit $LASTEXITCODE
