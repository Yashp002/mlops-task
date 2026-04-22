# MLOps Batch Signal Pipeline

A minimal MLOps-style batch job that computes a rolling mean signal on OHLCV stock data.
Deterministic (seeded), observable (structured logs), and Dockerized.

## Project Structure

mlops-task/
├── run.py
├── config.yaml
├── data.csv
├── requirements.txt
├── Dockerfile
├── metrics.json   ← generated on run
└── run.log        ← generated on run

## Local Run

pip install -r requirements.txt

python run.py --input data.csv --config config.yaml --output metrics.json --log-file run.log

## Docker Run

docker build -t mlops-task .
docker run --rm mlops-task

## Config

seed: 42       # for reproducibility
window: 5      # rolling mean window size
version: "v1"  # pipeline version tag

## Example metrics.json

{
  "version": "v1",
  "rows_processed": 10000,
  "metric": "signal_rate",
  "value": 0.499,
  "latency_ms": 130,
  "seed": 42,
  "status": "success"
}

## Design Decisions

- First (window-1) rows produce NaN rolling mean and are excluded from signal computation
- Signal = 1 if close > rolling_mean, else 0
- Metrics JSON is written in both success and error cases
- All paths are CLI args — no hardcoded paths anywhere