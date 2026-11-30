# Finding the right arXiv paper

A retrieval benchmark for the search stage of RAG. Given a real paper title, can a search index return its abstract? Each query has one directly checkable target, the paper's MAG ID. Titles are never appended to indexed text. This benchmark uses abstracts, so it does not test full-paper passage retrieval, answer generation or citation faithfulness.

[Read the experiment and results](REPORT.md) · [Leaderboard CSV](leaderboard.csv) · [Per-query rankings and timings](runs.csv)

## Reproduce the leaderboard

From this directory, with [uv](https://docs.astral.sh/uv/) installed:

```sh
uv run --python 3.12.7 benchmark.py
```

The script declares its dependencies inline and caches the checksum-verified archive in the system temporary directory. It overwrites the two CSVs after the experiment. No account, GPU or API key is required. The published run used Python 3.12.7, NumPy 2.1.2, SciPy 1.14.1, scikit-learn 1.5.2 and threadpoolctl 3.5.0 on a Windows laptop with an Intel Core Ultra 7 155H. BLAS and OpenMP use one thread. Latency varies by hardware and load.

## Protocol

- **Source.** The [Open Graph Benchmark arXiv collection](https://ogb.stanford.edu/docs/nodeprop/#ogbn-arxiv) links arXiv CS papers to MAG titles and abstracts. Read the first 50,000 unique numeric paper IDs in archive order with at least four title words and 40 abstract words. The SHA-256 digest in the script fixes the input. This is an independent retrieval task on OGB metadata, not an official OGB leaderboard submission.
- **Queries.** Sample 256 source titles without replacement using seed 173. Fit all vocabulary, TF-IDF and vector transformations on the searchable abstracts alone. The index contains the target abstracts, as it must for known-item search. Other relevant papers receive no credit. Token overlap between titles and abstracts can favor lexical search.
- **Chunking.** Compare whole abstracts with windows of 96 whitespace-delimited words, advanced by 80. The short final window is skipped if the previous window already covered the tail. Rank papers by their best chunk score before fusion.
- **Retrieval.** BM25 uses k1=1.2 and b=0.75, with lengths counted in retained vocabulary tokens. Two local dense representations start from sublinear TF-IDF: a trained 96-dimensional latent semantic analysis (LSA) model and a seeded 96-dimensional sparse random projection (RP) baseline. Neither uses a pretrained language encoder. Vector search uses exact cosine similarity.
- **Fusion and reranking.** Combine the top 100 paper IDs from each retriever using reciprocal rank fusion with k=60. Two inexpensive rerankers rescore the best 30 using the fraction of distinct query words or adjacent word pairs in the full abstract, weighted by 0.02. These are lexical rerankers. They do not invoke an LLM.
- **Metrics.** Hit@1 and Hit@10 count exact source-paper matches. MRR@10 awards 1/rank through rank ten, and zero outside it. CSV ranks of zero indicate a miss. p50 and p95 measure single-query wall time, including query transformation, chunk aggregation, fusion and any reranking. Each configuration gets one warm-up query.
- **Cost.** The final CSV column estimates marginal serving cost as mean wall seconds multiplied by $0.10/3,600, assuming a dedicated, continuously busy worker at an illustrative $0.10/hour. Actual hosted API charges were $0. Index building, idle capacity, storage, energy and generation are excluded. This is not an invoice or a cloud quote.

The included rankings make it possible to inspect failures or compute paired comparisons without rebuilding the index. This is a single-machine experiment; throughput under concurrency and performance on natural-language questions remain unmeasured.
