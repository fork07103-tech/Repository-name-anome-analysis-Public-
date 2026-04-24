from pathlib import Path
import os

import networkx as nx
import pandas as pd


BASE_DIR = Path(__file__).resolve().parent
OUTPUT_FILE = Path(os.environ.get("CLUSTERS_FILE", BASE_DIR / "clusters.xlsx"))


def build_demo_clusters():
    # Demo graph only. Replace these edges with your real on-chain relations.
    edges = [
        ("0xA1", "0xA2"),
        ("0xA2", "0xA3"),
        ("0xB1", "0xB2"),
        ("0xC1", "0xC2"),
        ("0xC2", "0xC3"),
        ("0xC3", "0xC4"),
    ]

    graph = nx.Graph()
    graph.add_edges_from(edges)

    rows = []
    for group_id, component in enumerate(nx.connected_components(graph), start=1):
        addresses = sorted(component)
        rows.append(
            {
                "group_id": group_id,
                "size": len(addresses),
                "addresses": ", ".join(addresses),
            }
        )

    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = build_demo_clusters()
    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_excel(OUTPUT_FILE, index=False)
    print(f"Generated {OUTPUT_FILE}")
