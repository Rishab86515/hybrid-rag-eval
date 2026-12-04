"""Run the golden set against vector-only, BM25-only and hybrid (RRF) retrieval.

Prints a summary table and writes reports/eval-report.md + reports/eval-results.csv.
Retrieval-only: no LLM is involved, so results are cheap to reproduce.
"""
import argparse
import csv
import random
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import yaml

MODES = ["vector", "bm25", "hybrid"]
KS = [1, 3, 5]
DEPTH = 10  # how deep we look for the first relevant hit (MRR@10)


# ---------- Metrics (inputs: ranked section ids, set of relevant section ids) ----------

def recall_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    """Share of the relevant sections that appear in the top k."""
    return len(set(ranked[:k]) & relevant) / len(relevant)


def precision_at_k(ranked: list[str], relevant: set[str], k: int) -> float:
    """Share of the top k results that are relevant (divides by k even if fewer were returned)."""
    return sum(1 for s in ranked[:k] if s in relevant) / k


def reciprocal_rank(ranked: list[str], relevant: set[str]) -> float:
    """1 / rank of the first relevant result, 0 if none was retrieved."""
    return next((1 / rank for rank, s in enumerate(ranked, start=1) if s in relevant), 0.0)


def score(ranked: list[str], relevant: set[str]) -> dict[str, float]:
    row = {f"R@{k}": recall_at_k(ranked, relevant, k) for k in KS}
    row |= {f"P@{k}": precision_at_k(ranked, relevant, k) for k in KS}
    row["MRR"] = reciprocal_rank(ranked, relevant)
    return row


def mean(rows: list[dict], key: str) -> float:
    return sum(r[key] for r in rows) / len(rows)


# ---------- Run ----------

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--golden", default="golden_set.yaml")
    parser.add_argument("--rrf-k", type=int, default=60, help="RRF constant k (default 60)")
    parser.add_argument("--fetch-k", type=int, default=20, help="candidates taken from each retriever before fusion")
    parser.add_argument("--out", default="reports")
    args = parser.parse_args()

    random.seed(0)
    np.random.seed(0)
    from rag import Retrievers  # imported late so --help is instant

    r = Retrievers(rrf_k=args.rrf_k, fetch_k=args.fetch_k)
    queries = yaml.safe_load(open(args.golden))["queries"]
    known = {c.metadata["section_id"] for c in r.chunks}
    unknown = {s for q in queries for s in q["relevant"]} - known
    if unknown:
        raise SystemExit(f"Golden set references sections not in the index: {sorted(unknown)}")

    results = []  # one row per (query, mode)
    for q in queries:
        relevant = set(q["relevant"])
        for mode in MODES:
            ranked = [d.metadata["section_id"] for d in r.search(mode, q["question"], DEPTH)]
            results.append({"id": q["id"], "type": q["type"], "question": q["question"], "mode": mode,
                            **score(ranked, relevant), "top5": " ".join(ranked[:5]),
                            "relevant": " ".join(q["relevant"])})

    summary = {m: {key: mean([x for x in results if x["mode"] == m], key)
                   for key in [f"R@{k}" for k in KS] + [f"P@{k}" for k in KS] + ["MRR"]} for m in MODES}
    print_table(summary, r.meta, len(queries))
    write_reports(Path(args.out), results, summary, r.meta, args, len(queries))


def summary_table(summary: dict) -> str:
    keys = [f"R@{k}" for k in KS] + [f"P@{k}" for k in KS] + ["MRR"]
    lines = ["| Retriever | " + " | ".join(keys) + " |", "|---|" + "---:|" * len(keys)]
    for m in MODES:
        lines.append(f"| {m} | " + " | ".join(f"{summary[m][k]:.3f}" for k in keys) + " |")
    return "\n".join(lines)


def print_table(summary, meta, n):
    print(f"\n{n} queries | embedder: {meta['embedder']} | {meta['n_chunks']} chunks from {meta['n_docs']} docs\n")
    print(summary_table(summary))


def write_reports(out: Path, results, summary, meta, args, n):
    out.mkdir(exist_ok=True)
    with open(out / "eval-results.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(results[0]))
        w.writeheader()
        w.writerows({k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()} for row in results)

    by = {(x["id"], x["mode"]): x for x in results}
    ids = list(dict.fromkeys(x["id"] for x in results))
    types = list(dict.fromkeys(x["type"] for x in results))

    def cell(row):  # "rank of first hit (found/needed in top 5)"
        rr = row["MRR"]
        needed = len(row["relevant"].split())
        found = round(row["R@5"] * needed)
        return f"{round(1 / rr)} ({found}/{needed})" if rr else f"miss (0/{needed})"

    type_rows = ["| Query type | n | " + " | ".join(f"{m} R@5 / MRR" for m in MODES) + " |", "|---|---:|" + "---|" * len(MODES)]
    for t in types:
        rows = [x for x in results if x["type"] == t]
        type_rows.append(f"| {t} | {len(rows) // len(MODES)} | " + " | ".join(
            f"{mean([x for x in rows if x['mode'] == m], 'R@5'):.3f} / {mean([x for x in rows if x['mode'] == m], 'MRR'):.3f}"
            for m in MODES) + " |")

    per_query = ["| id | type | question | " + " | ".join(MODES) + " |", "|---|---|---|" + "---|" * len(MODES)]
    for i in ids:
        q = by[(i, "vector")]
        per_query.append(f"| {i} | {q['type']} | {q['question']} | " + " | ".join(cell(by[(i, m)]) for m in MODES) + " |")

    v, h = summary["vector"], summary["hybrid"]
    better = [i for i in ids if by[(i, "hybrid")]["MRR"] > by[(i, "vector")]["MRR"]]
    worse = [i for i in ids if by[(i, "hybrid")]["MRR"] < by[(i, "vector")]["MRR"]]
    missed = [i for i in ids if by[(i, "hybrid")]["R@5"] == 0]
    type_delta = {t: mean([x for x in results if x["type"] == t and x["mode"] == "hybrid"], "MRR")
                  - mean([x for x in results if x["type"] == t and x["mode"] == "vector"], "MRR") for t in types}
    worst, best = min(type_delta, key=type_delta.get), max(type_delta, key=type_delta.get)

    report = f"""# Retrieval evaluation: vector-only vs hybrid (BM25 + vector, RRF)

- **Run date (UTC):** {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')}
- **Embedder:** `{meta['embedder']}`
- **Corpus:** `{meta['docs_dir']}/`, {meta['n_docs']} documents, {meta['n_chunks']} chunks
- **Chunking:** split on Markdown `#`/`##` headings, then RecursiveCharacterTextSplitter (chunk_size={meta['chunk_size']}, overlap={meta['chunk_overlap']}); title and heading prefixed to each chunk
- **Hybrid:** top {args.fetch_k} from each retriever, fused with Reciprocal Rank Fusion, k={args.rrf_k}
- **Golden set:** `{args.golden}`, {n} queries; relevance judged at section level
- **Metrics:** Recall@K, Precision@K for K = {', '.join(map(str, KS))}; MRR over the top {DEPTH}

## Results

{summary_table(summary)}

## By query type

{type_rows[0]}
{chr(10).join(type_rows[1:])}

## What this means

- Hybrid vs vector-only: Recall@5 {v['R@5']:.3f} → {h['R@5']:.3f} ({(h['R@5'] - v['R@5']) * 100:+.1f} pts), MRR {v['MRR']:.3f} → {h['MRR']:.3f} ({(h['MRR'] - v['MRR']) * 100:+.1f} pts).
- Hybrid ranked the first relevant section higher than vector-only on {len(better)} queries ({', '.join(better) or 'none'}) and lower on {len(worse)} ({', '.join(worse) or 'none'}).
- Queries hybrid missed entirely in the top 5: {', '.join(missed) or 'none'}.
- MRR change, hybrid minus vector, by query type: {', '.join(f"{t} {d * 100:+.1f} pts" for t, d in type_delta.items())}.
- Hybrid is not automatically better. RRF gives BM25 an equal vote, so on query types where BM25 is weak (here the weakest delta is **{worst}**) its noise can push good vector hits down; where BM25 is strong (here **{best}**) fusion pulls extra relevant sections up. Levers to test next, each re-run against this golden set before it ships: the RRF k, per-retriever weights, stemming in BM25, a stronger embedder (e.g. nomic-embed-text via Ollama), or a cross-encoder reranker.
- Precision@5 is capped by the golden set: a query with one relevant section can score at most 0.2 at K=5, so compare it between retrievers, not against 1.0.
- This is a 10-document fictional corpus and a golden set written by the same person as the documents, so absolute numbers are optimistic. What carries over to a real deployment is the method: the same script, run on the client's documents and the client's own questions, gives the numbers that matter.

## Per-query results

Cell = rank of the first relevant section in the top {DEPTH} (or `miss`), then relevant sections found in the top 5 / relevant sections listed.

{chr(10).join(per_query)}

Full ranked section ids for every query and retriever: `{out}/eval-results.csv`.
"""
    (out / "eval-report.md").write_text(report)
    print(f"\nWrote {out}/eval-report.md and {out}/eval-results.csv")


if __name__ == "__main__":
    main()
