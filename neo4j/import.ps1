# Import d'un échantillon dans Neo4j (L3) : export CSV, neo4j-admin import, contraintes, PAIR, contrôles.
# Usage : powershell -ExecutionPolicy Bypass -File neo4j\import.ps1 [-Store g1|g2|g3] [-SansPaires]
param(
    [ValidateSet("g1", "g2", "g3")][string]$Store = "g1",
    [switch]$SansPaires
)
$ErrorActionPreference = "Stop"
$racine = Split-Path -Parent $PSScriptRoot
$py = Join-Path $racine ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { throw "environnement virtuel absent : $py" }
$arguments = @("-X", "utf8", (Join-Path $PSScriptRoot "import.py"), "--store", $Store)
if ($SansPaires) { $arguments += "--sans-paires" }
Push-Location $racine
try { & $py @arguments; exit $LASTEXITCODE } finally { Pop-Location }
