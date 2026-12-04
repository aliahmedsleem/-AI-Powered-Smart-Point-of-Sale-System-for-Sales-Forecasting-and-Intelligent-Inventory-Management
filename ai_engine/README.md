# Demand Forecasting Engine

This directory is reserved for training and evaluation of demand forecasting models (seasonal naive baseline, Random Forest, XGBoost and LSTM experiments).

**Data integrity rules:** use chronological train/validation/test splits; never use future leakage; report MAE, RMSE, WAPE and bias. Models must not return fabricated forecasts. Prediction endpoints remain disabled until the evaluation and persistence pipeline has been implemented and validated.

Required eventual fields: `date`, `product_id`, `quantity_sold`; recommended covariates: `price`, `promotion`, `stockout`, `holiday`, and `store_id`.
