import os
from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, render_template

from analysis import (
    CORE_MIN_MATCHED_PAIRS,
    CORE_MIN_MATCH_TRADE_RATIO,
    OUTPUT_XLSX,
    QTY_TOLERANCE,
    WATCH_MIN_MATCHED_PAIRS,
    WATCH_MIN_MATCH_TRADE_RATIO,
    analyze_file,
)


BASE_DIR = Path(__file__).resolve().parent
CLUSTERS_FILE = Path(os.environ.get("CLUSTERS_FILE", BASE_DIR / "clusters.xlsx"))
DEMO_CLUSTERS_FILE = BASE_DIR / "demo_clusters.csv"
ANALYSIS_INPUT_FILE = Path(os.environ.get("ANALYSIS_INPUT_FILE", CLUSTERS_FILE))

ANALYSIS_CACHE = {
    "mtime": None,
    "payload": None,
}

app = Flask(__name__)


def serialize_value(value):
    if pd.isna(value):
        return None
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if hasattr(value, "item"):
        try:
            return value.item()
        except ValueError:
            pass
    return value


def serialize_records(df):
    frame = df.copy()
    for column in frame.columns:
        frame[column] = frame[column].map(serialize_value)
    return frame.to_dict(orient="records")


def build_analysis_payload(bundle):
    core_candidates = bundle["core_candidates"].copy()
    watch_candidates = bundle["watch_candidates"].copy()
    route_clusters = bundle["route_clusters"].copy()
    match_examples = bundle["match_examples"].copy()

    if not core_candidates.empty and not match_examples.empty:
        core_addresses = set(core_candidates["address"])
        match_examples = match_examples[match_examples["address"].isin(core_addresses)].copy()
        match_examples = match_examples.sort_values(["address", "qty_diff_pct", "time_gap_min"]).head(30)

    return {
        "meta": {
            "input_file": str(bundle["input_file"]),
            "output_workbook": str(OUTPUT_XLSX),
            "total_trades": int(len(bundle["trades"])),
            "time_min": serialize_value(bundle["trades"]["Time"].min()),
            "time_max": serialize_value(bundle["trades"]["Time"].max()),
            "qty_tolerance": QTY_TOLERANCE,
            "core_min_matched_pairs": CORE_MIN_MATCHED_PAIRS,
            "core_min_match_trade_ratio": CORE_MIN_MATCH_TRADE_RATIO,
            "watch_min_matched_pairs": WATCH_MIN_MATCHED_PAIRS,
            "watch_min_match_trade_ratio": WATCH_MIN_MATCH_TRADE_RATIO,
            "core_candidate_count": int(len(core_candidates)),
            "watch_candidate_count": int(len(watch_candidates)),
            "route_cluster_count": int(len(route_clusters)),
            "evidence_rows": int(len(match_examples)),
        },
        "core_candidates": serialize_records(core_candidates),
        "watch_candidates": serialize_records(watch_candidates),
        "route_clusters": serialize_records(route_clusters),
        "match_examples": serialize_records(match_examples),
    }


def get_analysis_payload():
    input_file = ANALYSIS_INPUT_FILE
    if not input_file.exists():
        raise FileNotFoundError(f"Analysis input file not found: {input_file}")

    input_mtime = input_file.stat().st_mtime
    if ANALYSIS_CACHE["mtime"] == input_mtime and ANALYSIS_CACHE["payload"] is not None:
        return ANALYSIS_CACHE["payload"]

    bundle = analyze_file(input_file=input_file, write_files=True)
    payload = build_analysis_payload(bundle)
    ANALYSIS_CACHE["mtime"] = input_mtime
    ANALYSIS_CACHE["payload"] = payload
    return payload


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/analysis-results")
def analysis_results():
    try:
        return jsonify(get_analysis_payload())
    except FileNotFoundError as error:
        return jsonify({"error": str(error)}), 404
    except Exception as error:
        return jsonify({"error": f"analysis failed: {error}"}), 500


@app.route("/clusters")
def clusters():
    if CLUSTERS_FILE.exists():
        df = pd.read_excel(CLUSTERS_FILE).fillna("")
        records = df.to_dict(orient="records")
        return jsonify(records)

    if not DEMO_CLUSTERS_FILE.exists():
        return jsonify({"error": "no data", "records": []}), 404

    df = pd.read_csv(DEMO_CLUSTERS_FILE).fillna("")
    records = df.to_dict(orient="records")
    return jsonify(records)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
