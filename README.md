# Hybrid RAG with measured retrieval

A small, reproducible RAG retrieval pipeline over internal documents: **BM25 + vector search fused with Reciprocal Rank Fusion**, stored in **ChromaDB**, embeddings from **Ollama** (`nomic-embed-text`) or a local sentence-transformers model, and an evaluation harness that scores **vector-only vs BM25-only vs hybrid** on a golden set with **Recall@K, Precision@K and MRR**.

The corpus in `docs/` is 10 short policies, runbooks and project notes for **Kestrel Ridge Logistics, a fictional company**. Swap in your own documents and questions and the same commands produce your numbers.

## Run it (3 commands)

```bash
make setup     # creates .venv and installs pinned requirements (~2 min, ~1.5 GB, mostly PyTorch)
make ingest    # chunks docs/ -> ChromaDB in ./index (uses Ollama if it is running, else the local model)
make eval      # runs the 26-query golden set, prints the table, writes reports/
```

Then `make test` for the unit tests, or ask a question:

```bash
.venv/bin/python ask.py "Can I expense a parking fine?"              # top passages + sources
.venv/bin/python ask.py "Can I expense a parking fine?" --llm ollama  # + generated answer, cited
```

Force an embedder with `make ingest EMBEDDER=local` or `make ingest EMBEDDER=ollama`. The index remembers which one it was built with, and `eval.py`/`ask.py` always query with that same embedder.

## Sample results

From an actual run on this repo (`make ingest EMBEDDER=local && make eval`), **embedder: `sentence-transformers/all-MiniLM-L6-v2` (local, CPU)**, 10 docs, 56 chunks, RRF k=60, 20 candidates per retriever. Full report: [`reports/eval-report.md`](reports/eval-report.md), raw rankings: [`reports/eval-results.csv`](reports/eval-results.csv).

| Retriever | R@1 | R@3 | R@5 | P@1 | P@3 | P@5 | MRR |
|---|---:|---:|---:|---:|---:|---:|---:|
| vector | 0.686 | 0.878 | 0.897 | 0.769 | 0.346 | 0.215 | 0.872 |
| bm25 | 0.513 | 0.744 | 0.782 | 0.615 | 0.308 | 0.200 | 0.700 |
| hybrid | 0.628 | 0.821 | 0.859 | 0.731 | 0.333 | 0.215 | 0.819 |

| Query type | n | vector R@5 / MRR | bm25 R@5 / MRR | hybrid R@5 / MRR |
|---|---:|---|---|---|
| literal | 9 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| paraphrase | 11 | 0.955 / 0.788 | 0.591 / 0.352 | 0.773 / 0.632 |
| multi_doc | 6 | 0.639 / 0.833 | 0.806 / 0.889 | 0.806 / 0.889 |

**Reading it honestly:** on this corpus hybrid did *not* beat vector-only overall. It helped on multi-document questions (Recall@5 0.639 → 0.806) and hurt on paraphrased ones, where BM25 shares few words with the answer and its noise pushes good vector hits down. That is exactly why the evaluation exists: "add BM25" is a hypothesis, and the golden set tells you per query type whether it pays off on *your* documents before you ship it. The report lists the next levers to test (RRF k, per-retriever weights, BM25 stemming, a stronger embedder such as `nomic-embed-text`, a reranker).

Determinism: re-running `make ingest && make eval` produced a byte-identical `eval-results.csv` (checked across a clean rebuild of `.venv` and `index/`).

## Architecture

```mermaid
flowchart LR
    D[docs/*.md] --> S[Split on # / ## headings<br/>then RecursiveCharacterTextSplitter<br/>800 chars, 100 overlap]
    S -->|chunks + doc/section metadata| C[(ChromaDB<br/>index/chroma)]
    S -->|chunks.jsonl| B[BM25 index<br/>rank_bm25, rebuilt on load]
    E[Embedder<br/>Ollama nomic-embed-text<br/>or local MiniLM] --> C
    Q[Question] --> V[Vector top-20]
    Q --> K[BM25 top-20]
    C --> V
    B --> K
    V --> R["Reciprocal Rank Fusion<br/>score = sum of 1/(k + rank)"]
    K --> R
    R --> T[Top-K passages + sources]
    T --> L[Optional: Ollama LLM answer<br/>ask.py --llm ollama]
    G[golden_set.yaml<br/>26 queries] --> EV[eval.py<br/>Recall@K, Precision@K, MRR]
    V --> EV
    K --> EV
    R --> EV
    EV --> RP[reports/eval-report.md + .csv]
```

| File | What it does |
|---|---|
| `rag.py` | Chunking, embedder selection, the three retrievers, and `rrf()` (the fusion, ~10 lines) |
| `ingest.py` | Builds `index/` (Chroma + chunk store + `meta.json` with embedder and chunking params) |
| `eval.py` | Metrics, golden set run, console table, Markdown + CSV report |
| `ask.py` | Question → passages with sources, optional Ollama answer |
| `golden_set.yaml` | 26 queries: 9 literal, 11 paraphrased, 6 multi-document |
| `test_rag.py` | RRF math and metrics on toy examples |

## How it works

- **Chunking.** Each Markdown file is split on its headings, then long sections by size. Every chunk carries `doc_id`, `title`, `section`, `source` and a stable id like `expense-policy#approval-limits`, and its text is prefixed with `Title > Section` so both retrievers see the context a bare paragraph lacks.
- **BM25.** `rank_bm25.BM25Okapi` over lowercase tokens (identifiers such as `ERR-DB-503` kept whole) with a short English stopword list. Ties are broken by chunk order, so rankings are deterministic.
- **Vector.** ChromaDB, cosine distance, persisted in `index/chroma`. Telemetry is switched off.
- **Hybrid (RRF).** Take the top 20 from each retriever and score each chunk by `sum(1 / (k + rank))` across the lists, k=60 by default (`eval.py --rrf-k 30` to change it). Only ranks are used, so BM25 scores and cosine similarities never need normalising.
- **Metrics.** Relevance is judged per section. Recall@K = relevant sections found in top K / relevant sections listed. Precision@K = relevant results in top K / K. MRR = mean of 1 / rank of the first relevant result (top 10). No LLM is involved in evaluation, so it is cheap and repeatable.

## Using it on your documents

1. Put your Markdown files in a folder (convert PDFs/Word first; the loader only reads `.md`) and run `.venv/bin/python ingest.py --docs path/to/your/docs`.
2. Open `index/chunks.jsonl` to see the section ids (`<file name>#<heading slug>`).
3. Write your golden set in the same format as `golden_set.yaml`: one entry per real question your staff ask, with the section ids that answer it and a `type` tag. 25 to 50 questions is enough to see differences; ask the people who own the documents to write or review them.
4. `.venv/bin/python eval.py --golden your_golden_set.yaml`. The run fails loudly if the golden set references a section that is not in the index, so typos cannot silently lower the score.

Change chunk size/overlap in `rag.py` (`CHUNK_SIZE`, `CHUNK_OVERLAP`), re-ingest, re-run eval, and compare reports.

## Fully local with Ollama

Nothing leaves the machine in either mode. With [Ollama](https://ollama.com) installed:

```bash
ollama pull nomic-embed-text
ollama pull llama3.2          # only needed for generated answers
make ingest                   # auto-detects Ollama on localhost:11434
make eval
.venv/bin/python ask.py "Who approves a 1,200 euro expense claim?" --llm ollama
```

The Ollama embedder adds the `search_document:` / `search_query:` prefixes that `nomic-embed-text` was trained with. The LLM runs with temperature 0 and a fixed seed and is told to answer only from the cited passages.

## Notes

- **`langchain-community` is not used.** Its current release (0.4.2) prints a sunset/deprecation warning on import, and its `BM25Retriever` is a thin wrapper around `rank_bm25`, so BM25 is called directly. The LangChain packages used are the current standalone integrations: `langchain-chroma`, `langchain-ollama`, `langchain-huggingface`, `langchain-text-splitters`.
- Tested on Python 3.13, macOS arm64. Versions are pinned in `requirements.txt`.
- The numbers above come from the local MiniLM embedder. The Ollama path is implemented but was not run on the machine that produced these results (no Ollama installed there).
