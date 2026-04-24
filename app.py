import os
from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, render_template


BASE_DIR = Path(__file__).resolve().parent
CLUSTERS_FILE = Path(os.environ.get("CLUSTERS_FILE", BASE_DIR / "clusters.xlsx"))

app = Flask(__name__)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/health")
def health():
    return jsonify({"status": "ok"})


@app.route("/clusters")
def clusters():
    if not CLUSTERS_FILE.exists():
        return jsonify({"error": "no data", "records": []}), 404

    df = pd.read_excel(CLUSTERS_FILE).fillna("")
    records = df.to_dict(orient="records")
    return jsonify(records)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
