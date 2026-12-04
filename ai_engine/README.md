# Aster POS forecasting engine

Official source: https://www.kaggle.com/competitions/m5-forecasting-accuracy/data

Download sales_train_evaluation.csv and calendar.csv under the competition terms. Do not commit raw datasets or model binaries.

From ai_engine:
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe prepare_m5.py --sales data/sales_train_evaluation.csv --calendar data/calendar.csv --limit 100
.\.venv\Scripts\python.exe train.py --data data/daily_sales.csv
.\.venv\Scripts\python.exe predict.py --data data/daily_sales.csv --horizon 30
.\.venv\Scripts\python.exe -m pytest -q
```

Models: seasonal naive, Random Forest, XGBoost. LSTM is planned. Model selection uses chronological validation MAE; the final test is separate and recursive, without future actual demand. The selected model is then refit on all available history for deployment. Metrics: MAE, RMSE, WAPE (fraction), bias. Default first 100 series are a development subset, not a representative full benchmark. M5 product IDs are not automatically mapped to POS products. No actual training results have been generated yet.

## LSTM comparison
Install PyTorch using https://pytorch.org/get-started/locally/ for your device. Then run `python train.py --data data/daily_sales.csv --lstm --epochs 15`. CUDA is selected automatically when available. The LSTM uses 28 daily observations, two recurrent layers of 64 hidden units, and recursive multi-day evaluation. A trusted local artifact can be loaded on CPU for inference.
