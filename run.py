import argparse
import json
import logging
import sys
import time

import numpy as np
import pandas as pd
import yaml


def setup_logging(log_file):
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[
            logging.FileHandler(log_file),
            logging.StreamHandler(sys.stdout),
        ],
    )


def load_config(config_path):
    try:
        with open(config_path, "r") as f:
            config = yaml.safe_load(f)
    except FileNotFoundError:
        raise ValueError(f"Config file not found: {config_path}")
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML config: {e}")

    if not isinstance(config, dict):
        raise ValueError("Config file is not a valid YAML mapping")

    for key in ["seed", "window", "version"]:
        if key not in config:
            raise ValueError(f"Missing required config field: '{key}'")

    if not isinstance(config["seed"], int):
        raise ValueError("Config 'seed' must be an integer")
    if not isinstance(config["window"], int) or config["window"] < 1:
        raise ValueError("Config 'window' must be a positive integer")
    if not isinstance(config["version"], str):
        raise ValueError("Config 'version' must be a string")

    return config


def load_data(input_path):
    try:
        # Handle quote-wrapped CSV format
        with open(input_path, "r") as f:
            lines = f.read().strip().split("\n")
        stripped = [line.strip().strip('"').strip('\r') for line in lines if line.strip()]
        clean = "\n".join(stripped)
        import io
        df = pd.read_csv(io.StringIO(clean))
    except FileNotFoundError:
        raise ValueError(f"Input file not found: {input_path}")
    except pd.errors.EmptyDataError:
        raise ValueError("Input CSV is empty")
    except Exception as e:
        raise ValueError(f"Failed to read CSV: {e}")

    if df.empty:
        raise ValueError("Input CSV has no rows")
    if "close" not in df.columns:
        raise ValueError(f"Required column 'close' not found. Columns present: {list(df.columns)}")

    return df


def write_metrics(output_path, data):
    with open(output_path, "w") as f:
        json.dump(data, f, indent=2)


def main():
    parser = argparse.ArgumentParser(description="MLOps batch signal pipeline")
    parser.add_argument("--input", required=True, help="Path to input CSV")
    parser.add_argument("--config", required=True, help="Path to config YAML")
    parser.add_argument("--output", required=True, help="Path to output metrics JSON")
    parser.add_argument("--log-file", required=True, help="Path to log file")
    args = parser.parse_args()

    setup_logging(args.log_file)
    log = logging.getLogger(__name__)

    start_time = time.time()
    version = "v1"

    log.info("=" * 50)
    log.info("Job started")
    log.info(f"Input: {args.input}")
    log.info(f"Config: {args.config}")
    log.info(f"Output: {args.output}")
    log.info(f"Log file: {args.log_file}")

    try:
        # 1. Load and validate config
        log.info("Loading config...")
        config = load_config(args.config)
        version = config["version"]
        seed = config["seed"]
        window = config["window"]
        log.info(f"Config valid — seed={seed}, window={window}, version={version}")

        # 2. Set seed for reproducibility
        np.random.seed(seed)
        log.info(f"Seed set: {seed}")

        # 3. Load and validate data
        log.info(f"Loading data from {args.input}...")
        df = load_data(args.input)
        rows_total = len(df)
        log.info(f"Data loaded — {rows_total} rows, columns: {list(df.columns)}")

        # 4. Compute rolling mean
        log.info(f"Computing rolling mean on 'close' with window={window}...")
        df["rolling_mean"] = df["close"].rolling(window=window).mean()
        warmup_rows = window - 1
        log.info(f"Rolling mean computed — first {warmup_rows} rows are NaN (warm-up), excluded from signal")

        # 5. Generate signal on valid rows only
        log.info("Generating binary signal (1 if close > rolling_mean, else 0)...")
        df_valid = df.dropna(subset=["rolling_mean"]).copy()
        df_valid["signal"] = (df_valid["close"] > df_valid["rolling_mean"]).astype(int)
        rows_with_signal = len(df_valid)
        log.info(f"Signal generated on {rows_with_signal} rows")

        # 6. Compute metrics
        signal_rate = round(float(df_valid["signal"].mean()), 4)
        latency_ms = int((time.time() - start_time) * 1000)

        log.info(f"rows_processed={rows_total}")
        log.info(f"signal_rate={signal_rate}")
        log.info(f"latency_ms={latency_ms}")

        result = {
            "version": version,
            "rows_processed": rows_total,
            "metric": "signal_rate",
            "value": signal_rate,
            "latency_ms": latency_ms,
            "seed": seed,
            "status": "success",
        }

        write_metrics(args.output, result)
        log.info(f"Metrics written to {args.output}")
        log.info("Job completed successfully")
        log.info("=" * 50)

        print(json.dumps(result, indent=2))
        sys.exit(0)

    except Exception as e:
        log.error(f"Job failed: {e}")
        error_result = {
            "version": version,
            "status": "error",
            "error_message": str(e),
        }
        write_metrics(args.output, error_result)
        log.info("Error metrics written")
        log.info("=" * 50)
        print(json.dumps(error_result, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()