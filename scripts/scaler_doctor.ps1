# Is everything ready for work inside Scaler 3? Reads only. -Calibrate also stores where this Scaler shows its controls; -Json for programs.
param([switch]$Calibrate, [switch]$Json)
. (Join-Path $PSScriptRoot '_common.ps1')
$a = @('-m', 'nocturne.scaler.doctor')
if ($Calibrate) { $a += '--calibrate' }
if ($Json) { $a += '--json' }
& $NOCTURNE_PY @a
exit $LASTEXITCODE