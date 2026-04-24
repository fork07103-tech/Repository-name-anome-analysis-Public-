from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT_FILE = BASE_DIR / "clusters.xlsx"
OUTPUT_DIR = BASE_DIR / "outputs"
OUTPUT_XLSX = OUTPUT_DIR / "grid_analysis_results.xlsx"
OUTPUT_REPORT = OUTPUT_DIR / "grid_analysis_report.md"
QTY_TOLERANCE = 0.20
CORE_MIN_MATCHED_PAIRS = 5
CORE_MIN_MATCH_TRADE_RATIO = 0.50
WATCH_MIN_MATCHED_PAIRS = 3
WATCH_MIN_MATCH_TRADE_RATIO = 0.50

REQUIRED_COLUMNS = [
    "Time",
    "TxHash",
    "Direction",
    "TxFrom (EOA)",
    "TxTo (Contract)",
    "EventSender/From",
    "Amount0 (USDT)",
    "Amount1 (ANOME)",
    "Price (Avg)",
]


def resolve_input_file() -> Path:
    if len(sys.argv) > 1:
        return Path(sys.argv[1]).expanduser().resolve()

    env_path = os.environ.get("ANALYSIS_INPUT_FILE")
    if env_path:
        return Path(env_path).expanduser().resolve()

    return DEFAULT_INPUT_FILE


def load_trades(input_file: Path) -> pd.DataFrame:
    df = pd.read_excel(input_file)

    missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    df = df.copy()
    df["Time"] = pd.to_datetime(df["Time"])
    df["token_qty"] = df["Amount1 (ANOME)"].abs().astype(float)
    df["usd_qty"] = df["Amount0 (USDT)"].abs().astype(float)
    df["Price (Avg)"] = df["Price (Avg)"].astype(float)
    return df.sort_values("Time").reset_index(drop=True)


def best_match(candidates: list[dict], trade_time: pd.Timestamp, qty: float) -> tuple[int | None, float | None]:
    best_index = None
    best_score = None

    for index, candidate in enumerate(candidates):
        qty_diff_pct = abs(candidate["token_qty"] - qty) / max(candidate["token_qty"], qty)
        if qty_diff_pct > QTY_TOLERANCE:
            continue

        score = (qty_diff_pct, abs((candidate["time"] - trade_time).total_seconds()))
        if best_score is None or score < best_score:
            best_index = index
            best_score = score

    if best_index is None:
        return None, None

    return best_index, float(best_score[0])


def match_round_trips(address: str, trades: pd.DataFrame) -> pd.DataFrame:
    unmatched_buys: list[dict] = []
    unmatched_sells: list[dict] = []
    matches: list[dict] = []

    for _, row in trades.sort_values("Time").iterrows():
        current = {
            "time": row["Time"],
            "token_qty": float(row["token_qty"]),
            "usd_qty": float(row["usd_qty"]),
            "price": float(row["Price (Avg)"]),
            "txhash": row["TxHash"],
            "tx_to": row["TxTo (Contract)"],
            "event_sender": row["EventSender/From"],
        }

        if row["Direction"] == "Buy":
            match_index, qty_diff_pct = best_match(unmatched_sells, current["time"], current["token_qty"])
            if match_index is None:
                unmatched_buys.append(current)
                continue

            sell = unmatched_sells.pop(match_index)
            buy = current
            matches.append(
                {
                    "address": address,
                    "cycle_type": "sell_then_buy",
                    "buy_time": buy["time"],
                    "sell_time": sell["time"],
                    "buy_qty": buy["token_qty"],
                    "sell_qty": sell["token_qty"],
                    "qty_diff_pct": qty_diff_pct,
                    "buy_price": buy["price"],
                    "sell_price": sell["price"],
                    "edge_pct": (sell["price"] - buy["price"]) / buy["price"] if buy["price"] else 0.0,
                    "time_gap_min": (buy["time"] - sell["time"]).total_seconds() / 60,
                    "buy_txhash": buy["txhash"],
                    "sell_txhash": sell["txhash"],
                    "buy_tx_to": buy["tx_to"],
                    "sell_tx_to": sell["tx_to"],
                    "buy_event_sender": buy["event_sender"],
                    "sell_event_sender": sell["event_sender"],
                }
            )
            continue

        match_index, qty_diff_pct = best_match(unmatched_buys, current["time"], current["token_qty"])
        if match_index is None:
            unmatched_sells.append(current)
            continue

        buy = unmatched_buys.pop(match_index)
        sell = current
        matches.append(
            {
                "address": address,
                "cycle_type": "buy_then_sell",
                "buy_time": buy["time"],
                "sell_time": sell["time"],
                "buy_qty": buy["token_qty"],
                "sell_qty": sell["token_qty"],
                "qty_diff_pct": qty_diff_pct,
                "buy_price": buy["price"],
                "sell_price": sell["price"],
                "edge_pct": (sell["price"] - buy["price"]) / buy["price"] if buy["price"] else 0.0,
                "time_gap_min": (sell["time"] - buy["time"]).total_seconds() / 60,
                "buy_txhash": buy["txhash"],
                "sell_txhash": sell["txhash"],
                "buy_tx_to": buy["tx_to"],
                "sell_tx_to": sell["tx_to"],
                "buy_event_sender": buy["event_sender"],
                "sell_event_sender": sell["event_sender"],
            }
        )

    return pd.DataFrame(matches)


def dominant_value(series: pd.Series) -> str:
    if series.empty:
        return ""
    return str(series.value_counts().idxmax())


def build_address_summary(trades: pd.DataFrame, matches: pd.DataFrame) -> dict:
    buy_trades = trades[trades["Direction"] == "Buy"]
    sell_trades = trades[trades["Direction"] == "Sell"]

    buy_volume = float(buy_trades["token_qty"].sum())
    sell_volume = float(sell_trades["token_qty"].sum())
    matched_buy_volume = float(matches["buy_qty"].sum()) if not matches.empty else 0.0
    matched_sell_volume = float(matches["sell_qty"].sum()) if not matches.empty else 0.0

    return {
        "address": trades["TxFrom (EOA)"].iloc[0],
        "total_trades": int(len(trades)),
        "buy_trades": int(len(buy_trades)),
        "sell_trades": int(len(sell_trades)),
        "matched_pairs": int(len(matches)),
        "match_trade_ratio": round((2 * len(matches)) / len(trades), 4) if len(trades) else 0.0,
        "matched_buy_volume_ratio": round(matched_buy_volume / buy_volume, 4) if buy_volume else 0.0,
        "matched_sell_volume_ratio": round(matched_sell_volume / sell_volume, 4) if sell_volume else 0.0,
        "median_qty_diff_pct": round(float(matches["qty_diff_pct"].median()), 4) if not matches.empty else None,
        "avg_qty_diff_pct": round(float(matches["qty_diff_pct"].mean()), 4) if not matches.empty else None,
        "median_time_gap_min": round(float(matches["time_gap_min"].median()), 2) if not matches.empty else None,
        "positive_edge_ratio": round(float((matches["edge_pct"] > 0).mean()), 4) if not matches.empty else None,
        "median_edge_pct": round(float(matches["edge_pct"].median()), 4) if not matches.empty else None,
        "time_min": trades["Time"].min(),
        "time_max": trades["Time"].max(),
        "top_tx_to_contract": dominant_value(trades["TxTo (Contract)"]),
        "top_event_sender": dominant_value(trades["EventSender/From"]),
    }


def select_match_examples(matches: pd.DataFrame, top_n: int = 5) -> pd.DataFrame:
    if matches.empty:
        return matches

    examples = []
    for address, group in matches.groupby("address"):
        ranked = group.sort_values(["qty_diff_pct", "time_gap_min", "sell_time", "buy_time"]).head(top_n)
        examples.append(ranked)

    return pd.concat(examples, ignore_index=True)


def build_route_clusters(core_candidates: pd.DataFrame) -> pd.DataFrame:
    if core_candidates.empty:
        return pd.DataFrame()

    route_summary = (
        core_candidates.groupby(["top_tx_to_contract", "top_event_sender"], dropna=False)
        .agg(
            address_count=("address", "nunique"),
            addresses=("address", lambda x: ", ".join(sorted(set(map(str, x))))),
            total_matched_pairs=("matched_pairs", "sum"),
            avg_match_trade_ratio=("match_trade_ratio", "mean"),
        )
        .reset_index()
        .sort_values(["address_count", "total_matched_pairs"], ascending=[False, False])
    )

    route_summary = route_summary[route_summary["address_count"] >= 2].copy()
    route_summary["avg_match_trade_ratio"] = route_summary["avg_match_trade_ratio"].round(4)
    return route_summary


def write_outputs(
    input_file: Path,
    trades: pd.DataFrame,
    summary_df: pd.DataFrame,
    core_candidates: pd.DataFrame,
    watch_candidates: pd.DataFrame,
    match_examples: pd.DataFrame,
    route_clusters: pd.DataFrame,
) -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with pd.ExcelWriter(OUTPUT_XLSX, engine="openpyxl") as writer:
        summary_df.to_excel(writer, sheet_name="all_addresses", index=False)
        core_candidates.to_excel(writer, sheet_name="core_candidates", index=False)
        watch_candidates.to_excel(writer, sheet_name="watch_candidates", index=False)
        match_examples.to_excel(writer, sheet_name="match_examples", index=False)
        route_clusters.to_excel(writer, sheet_name="route_clusters", index=False)
        trades.head(200).to_excel(writer, sheet_name="raw_sample", index=False)

    report_lines = [
        "# Grid Trading Address Analysis",
        "",
        f"- Input file: `{input_file}`",
        f"- Total trades: `{len(trades)}`",
        f"- Time range: `{trades['Time'].min()}` to `{trades['Time'].max()}`",
        f"- Quantity tolerance: `{QTY_TOLERANCE:.0%}`",
        f"- Core candidate threshold: `matched_pairs >= {CORE_MIN_MATCHED_PAIRS}` and `match_trade_ratio >= {CORE_MIN_MATCH_TRADE_RATIO:.0%}`",
        f"- Watch candidate threshold: `matched_pairs >= {WATCH_MIN_MATCHED_PAIRS}` and `match_trade_ratio >= {WATCH_MIN_MATCH_TRADE_RATIO:.0%}`",
        "",
        "## Method",
        "",
        "1. Group trades by `TxFrom (EOA)`.",
        "2. Sort each address by time.",
        "3. Match opposite-direction trades only when ANOME quantity difference is within 20%.",
        "4. Use chronological greedy matching so one trade can only support one round trip.",
        "5. Rank addresses by repeated matched round trips, coverage ratio, and price edge behavior.",
        "",
        "## Core Candidates",
        "",
    ]

    if core_candidates.empty:
        report_lines.append("No core candidates found under the current threshold.")
    else:
        for _, row in core_candidates.iterrows():
            report_lines.extend(
                [
                    f"- `{row['address']}`: matched_pairs=`{row['matched_pairs']}`, match_trade_ratio=`{row['match_trade_ratio']:.2%}`, "
                    f"median_qty_diff_pct=`{row['median_qty_diff_pct']:.2%}`, median_time_gap_min=`{row['median_time_gap_min']}`.",
                    f"  dominant_route=`{row['top_tx_to_contract']}` / `{row['top_event_sender']}`.",
                ]
            )

    OUTPUT_REPORT.write_text("\n".join(report_lines), encoding="utf-8")


def analyze_file(input_file: Path | None = None, write_files: bool = True) -> dict:
    input_file = input_file or resolve_input_file()
    if not input_file.exists():
        raise FileNotFoundError(f"Input file not found: {input_file}")

    trades = load_trades(input_file)

    summary_rows = []
    all_matches = []
    for address, group in trades.groupby("TxFrom (EOA)"):
        matches = match_round_trips(address, group)
        if matches.empty:
            continue

        summary_rows.append(build_address_summary(group, matches))
        all_matches.append(matches)

    if not summary_rows:
        raise RuntimeError("No matched opposite-direction trades found under the current tolerance.")

    summary_df = pd.DataFrame(summary_rows).sort_values(
        ["matched_pairs", "match_trade_ratio", "positive_edge_ratio"],
        ascending=[False, False, False],
    )

    core_candidates = summary_df[
        (summary_df["matched_pairs"] >= CORE_MIN_MATCHED_PAIRS)
        & (summary_df["match_trade_ratio"] >= CORE_MIN_MATCH_TRADE_RATIO)
    ].copy()

    watch_candidates = summary_df[
        (summary_df["matched_pairs"] >= WATCH_MIN_MATCHED_PAIRS)
        & (summary_df["match_trade_ratio"] >= WATCH_MIN_MATCH_TRADE_RATIO)
    ].copy()

    matches_df = pd.concat(all_matches, ignore_index=True)
    match_examples = select_match_examples(matches_df, top_n=5)
    route_clusters = build_route_clusters(core_candidates)

    if write_files:
        write_outputs(
            input_file=input_file,
            trades=trades,
            summary_df=summary_df,
            core_candidates=core_candidates,
            watch_candidates=watch_candidates,
            match_examples=match_examples,
            route_clusters=route_clusters,
        )

    return {
        "input_file": input_file,
        "trades": trades,
        "summary_df": summary_df,
        "core_candidates": core_candidates,
        "watch_candidates": watch_candidates,
        "match_examples": match_examples,
        "route_clusters": route_clusters,
    }


def main() -> None:
    bundle = analyze_file()
    input_file = bundle["input_file"]
    core_candidates = bundle["core_candidates"]
    watch_candidates = bundle["watch_candidates"]

    print(f"Input file: {input_file}")
    print(f"Output workbook: {OUTPUT_XLSX}")
    print(f"Output report: {OUTPUT_REPORT}")
    print(f"Core candidates: {len(core_candidates)}")
    print(f"Watch candidates: {len(watch_candidates)}")
    if not core_candidates.empty:
        print(core_candidates.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
