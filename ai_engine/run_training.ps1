param(
    [int]$Limit = 100,
    [int]$Epochs = 15,
    [switch]$SkipLSTM
)
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Invoke-Checked {
    param([string]$Executable,[string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Command failed: $Executable ($LASTEXITCODE)" }
}
if (!(Test-Path "data/sales_train_evaluation.csv") -or !(Test-Path "data/calendar.csv")) {
    throw "Download M5 sales_train_evaluation.csv and calendar.csv into ai_engine/data first."
}
if (!(Test-Path ".venv/Scripts/python.exe")) {
    Invoke-Checked "py" @("-3.12","-m","venv",".venv")
}
$Python = (Resolve-Path ".venv/Scripts/python.exe").Path
Invoke-Checked $Python @("-m","pip","install","-r","requirements.txt")
if (!$SkipLSTM) {
    Invoke-Checked $Python @("-c","import torch; print('PyTorch:',torch.__version__); print('CUDA:',torch.cuda.is_available())")
}
Invoke-Checked $Python @("-m","pytest","-q")
Invoke-Checked $Python @("prepare_m5.py","--sales","data/sales_train_evaluation.csv","--calendar","data/calendar.csv","--limit","$Limit")
$TrainArgs = @("train.py","--data","data/daily_sales.csv","--output","artifacts/m5","--epochs","$Epochs")
if (!$SkipLSTM) { $TrainArgs += "--lstm" }
Invoke-Checked $Python $TrainArgs
Invoke-Checked $Python @("predict.py","--data","data/daily_sales.csv","--artifact","artifacts/m5/model.joblib","--output","artifacts/m5/forecast.csv","--horizon","30")
Get-Content "artifacts/m5/metrics.json"
