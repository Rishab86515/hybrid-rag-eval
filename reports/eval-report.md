# Retrieval evaluation: vector-only vs hybrid (BM25 + vector, RRF)

- **Run date (UTC):** 2026-12-04 11:37
- **Embedder:** `local/sentence-transformers/all-MiniLM-L6-v2`
- **Corpus:** `docs/`, 10 documents, 56 chunks
- **Chunking:** split on Markdown `#`/`##` headings, then RecursiveCharacterTextSplitter (chunk_size=800, overlap=100); title and heading prefixed to each chunk
- **Hybrid:** top 20 from each retriever, fused with Reciprocal Rank Fusion, k=60
- **Golden set:** `golden_set.yaml`, 26 queries; relevance judged at section level
- **Metrics:** Recall@K, Precision@K for K = 1, 3, 5; MRR over the top 10

## Results

| Retriever | R@1 | R@3 | R@5 | P@1 | P@3 | P@5 | MRR |
|---|---:|---:|---:|---:|---:|---:|---:|
| vector | 0.686 | 0.878 | 0.897 | 0.769 | 0.346 | 0.215 | 0.872 |
| bm25 | 0.513 | 0.744 | 0.782 | 0.615 | 0.308 | 0.200 | 0.700 |
| hybrid | 0.628 | 0.821 | 0.859 | 0.731 | 0.333 | 0.215 | 0.819 |

## By query type

| Query type | n | vector R@5 / MRR | bm25 R@5 / MRR | hybrid R@5 / MRR |
|---|---:|---|---|---|
| literal | 9 | 1.000 / 1.000 | 1.000 / 1.000 | 1.000 / 1.000 |
| paraphrase | 11 | 0.955 / 0.788 | 0.591 / 0.352 | 0.773 / 0.632 |
| multi_doc | 6 | 0.639 / 0.833 | 0.806 / 0.889 | 0.806 / 0.889 |

## What this means

- Hybrid vs vector-only: Recall@5 0.897 → 0.859 (-3.8 pts), MRR 0.872 → 0.819 (-5.3 pts).
- Hybrid ranked the first relevant section higher than vector-only on 2 queries (q20, q23) and lower on 5 (q11, q14, q16, q17, q24).
- Queries hybrid missed entirely in the top 5: q11, q16.
- MRR change, hybrid minus vector, by query type: literal +0.0 pts, paraphrase -15.6 pts, multi_doc +5.6 pts.
- Hybrid is not automatically better. RRF gives BM25 an equal vote, so on query types where BM25 is weak (here the weakest delta is **paraphrase**) its noise can push good vector hits down; where BM25 is strong (here **multi_doc**) fusion pulls extra relevant sections up. Levers to test next, each re-run against this golden set before it ships: the RRF k, per-retriever weights, stemming in BM25, a stronger embedder (e.g. nomic-embed-text via Ollama), or a cross-encoder reranker.
- Precision@5 is capped by the golden set: a query with one relevant section can score at most 0.2 at K=5, so compare it between retrievers, not against 1.0.
- This is a 10-document fictional corpus and a golden set written by the same person as the documents, so absolute numbers are optimistic. What carries over to a real deployment is the method: the same script, run on the client's documents and the client's own questions, gives the numbers that matter.

## Per-query results

Cell = rank of the first relevant section in the top 10 (or `miss`), then relevant sections found in the top 5 / relevant sections listed.

| id | type | question | vector | bm25 | hybrid |
|---|---|---|---|---|---|
| q01 | literal | How many days of annual leave do full-time employees get? | 1 (1/1) | 1 (1/1) | 1 (1/1) |
| q02 | literal | What does error code ERR-DB-503 mean? | 1 (1/1) | 1 (1/1) | 1 (1/1) |
| q03 | literal | What is the hotel cap per night in Zurich? | 1 (1/1) | 1 (1/1) | 1 (1/1) |
| q04 | literal | Which patronictl command promotes the replica? | 1 (1/1) | 1 (1/1) | 1 (1/1) |
| q05 | literal | What is the weekly on-call stipend? | 1 (1/1) | 1 (1/1) | 1 (1/1) |
| q06 | literal | How much of the Project Atlas budget has been spent to date? | 1 (1/1) | 1 (1/1) | 1 (1/1) |
| q07 | literal | What are the core collaboration hours? | 1 (1/1) | 1 (1/1) | 1 (1/1) |
| q08 | literal | When is the peak-season deploy freeze? | 1 (1/1) | 1 (1/1) | 1 (1/1) |
| q09 | literal | What is the security hotline extension? | 1 (1/1) | 1 (1/1) | 1 (1/1) |
| q10 | paraphrase | My dad passed away. How much paid time off can I take? | 1 (1/1) | 3 (1/1) | 1 (1/1) |
| q11 | paraphrase | I left my work laptop on the train, what should I do? | 3 (1/1) | miss (0/1) | 7 (0/1) |
| q12 | paraphrase | Will the company pay me back for a speeding ticket I got on a business trip? | 1 (1/1) | 2 (1/1) | 1 (1/1) |
| q13 | paraphrase | How do we classify how serious a shipment tracking outage is? | 1 (1/1) | 3 (1/1) | 1 (1/1) |
| q14 | paraphrase | We are expecting a baby in spring. How much time off do I get as the main carer? | 1 (1/1) | miss (0/1) | 3 (1/1) |
| q15 | paraphrase | Can I spend a month working from my family's place in Spain? | 1 (1/1) | 1 (1/1) | 1 (1/1) |
| q16 | paraphrase | Who needs to sign off a €1,200 reimbursement request? | 1 (1/1) | miss (0/1) | 7 (0/1) |
| q17 | paraphrase | How fast do I have to react when I get woken up by an alert at night? | 1 (1/1) | miss (0/1) | 3 (1/1) |
| q18 | paraphrase | Why is the new warehouse system behind schedule? | 2 (1/2) | 5 (1/2) | 2 (1/2) |
| q19 | paraphrase | Is it okay to paste a customer's credit card number into a support ticket? | 2 (1/1) | 1 (1/1) | 2 (1/1) |
| q20 | paraphrase | What should I do on my very first day as a new developer? | 3 (1/1) | 2 (1/1) | 1 (1/1) |
| q21 | multi_doc | What do I get for being paged on a weekend while on call? | 1 (1/2) | 1 (2/2) | 1 (2/2) |
| q22 | multi_doc | Can we roll back the tracking API on a Friday during an outage? | 1 (1/3) | 1 (1/3) | 1 (1/3) |
| q23 | multi_doc | Who decides whether to fail over the orders database, and what else is that person responsible for? | 2 (1/2) | 1 (1/2) | 1 (1/2) |
| q24 | multi_doc | What security setup do I need before I get production access as a new engineer? | 2 (1/2) | 3 (2/2) | 3 (2/2) |
| q25 | multi_doc | I work from home. What do I need and how much can I expense for a chair and monitor? | 1 (2/2) | 1 (2/2) | 1 (2/2) |
| q26 | multi_doc | During an incident, how often do we update the status page? | 1 (2/2) | 1 (2/2) | 1 (2/2) |

Full ranked section ids for every query and retriever: `reports/eval-results.csv`.
