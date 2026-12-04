param(
    [ValidateSet("M5","POS")][string]$Mode="M5",
    [string]$Python="$env:USERPROFILE\venvs\aster-ai\Scripts\python.exe",
    [int]$Limit=1000,
    [ValidateSet(7,14,30)][int]$Horizon=30,
    [int]$Epochs=15,
    [ValidateSet("cuda","cpu")][string]$Device="cuda",
    [switch]$SkipLSTM
)
$ErrorActionPreference="Stop"
Set-Location $PSScriptRoot
if (!(Test-Path $Python)) { throw "Python environment not found: $Python" }
function Run-Python {
    & $Python @args
    if ($LASTEXITCODE -ne 0) { throw "Python failed: $args" }
}
Run-Python -m pip install -r requirements.txt
if (!$SkipLSTM) {
    Run-Python -c "import torch; print(torch.__version__); print('CUDA:',torch.cuda.is_available())"
    if ($Device -eq "cuda") { Run-Python -c "import torch; assert torch.cuda.is_available(), 'CUDA unavailable'" }
}
Run-Python -m pytest -q
if ($Mode -eq "M5") {
    $Data="data/daily_sales_v2.csv"
    $Calendar="data/calendar.csv"
    $Output="artifacts/m5_v2"
    Run-Python -u prepare_m5_v2.py --sales data/sales_train_evaluation.csv --calendar $Calendar --prices data/sell_prices.csv --output $Data --limit $Limit
} else {
    $Data="data/pos_v2.csv"
    $Calendar="data/pos_calendar.csv"
    $Output="artifacts/pos_v2"
    Run-Python -u prepare_pos_v2.py --source data/pos_sales.csv --output $Data --calendar-output $Calendar --horizon $Horizon
}
$TrainArgs=@("-u","train_v2.py","--data",$Data,"--calendar",$Calendar,"--output",$Output,"--horizon",$Horizon,"--device",$Device,"--epochs",$Epochs)
if (!$SkipLSTM) { $TrainArgs += "--lstm" }
Run-Python @TrainArgs
Run-Python -u predict_v2.py --data $Data --calendar $Calendar --artifact "$Output/model.joblib" --output "$Output/forecast.csv" --horizon $Horizon
Get-Content "$Output/metrics.json"
Write-Host "Completed $Mode training. Artifacts: $Output"
