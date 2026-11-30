# Finding a paper when all you remember is the title

A reader pastes a paper title into a research assistant. Before the assistant can quote or summarize anything, it needs to find the paper. I tested that first step against 50,000 arXiv abstracts. I withheld the titles from the index and used 256 of them as queries. The original paper ID let me check each result automatically.

The highest measured MRR@10 was **0.8285** with **BM25 on whole abstracts**. It put the correct paper first for 195 of 256 titles. Its p95 latency was 6.32 ms. All methods ran locally on the same laptop.

Against whole-abstract hybrid retrieval with bigram reranking, the top configuration changed mean reciprocal rank by +0.1915. A paired bootstrap of the 256 titles gives a descriptive 95% interval of [+0.1426, +0.2426]. This interval does not adjust for selecting the best of 14 configurations on the same titles.

| Index | Method | Hit@1 | Hit@10 | MRR@10 | Median ms | p95 ms | Modeled USD / 1M queries |
|---|---|---:|---:|---:|---:|---:|---:|
| whole | BM25 | 0.7617 | 0.9375 | 0.8285 | 5.03 | 6.32 | 0.13 |
| window | BM25 | 0.7305 | 0.9258 | 0.804 | 5.98 | 8.28 | 0.16 |
| whole | BM25+LSA/bigrams | 0.5273 | 0.8516 | 0.637 | 18.33 | 22.55 | 0.51 |
| whole | BM25+LSA/coverage | 0.4922 | 0.8555 | 0.6133 | 18.07 | 21.92 | 0.51 |
| window | BM25+LSA/bigrams | 0.4219 | 0.8281 | 0.5569 | 22.4 | 25.89 | 0.62 |
| window | BM25+LSA/coverage | 0.375 | 0.8555 | 0.5324 | 22.92 | 27.7 | 0.64 |
| whole | BM25+RP | 0.3008 | 0.8555 | 0.4736 | 11.66 | 14.18 | 0.32 |
| whole | BM25+LSA | 0.332 | 0.7461 | 0.4567 | 16.66 | 20.32 | 0.46 |
| window | BM25+RP | 0.2578 | 0.8281 | 0.4218 | 14.36 | 17.13 | 0.39 |
| window | BM25+LSA | 0.2031 | 0.7305 | 0.3343 | 20.96 | 26.63 | 0.60 |
| whole | LSA | 0.1289 | 0.3203 | 0.1811 | 10.56 | 14.37 | 0.31 |
| whole | RP | 0.0781 | 0.1914 | 0.1137 | 6.21 | 8.28 | 0.17 |
| window | RP | 0.043 | 0.1523 | 0.0746 | 8.09 | 9.16 | 0.22 |
| window | LSA | 0.0312 | 0.1602 | 0.0629 | 13.25 | 15.25 | 0.37 |

## What changes when you split the abstract?

- **BM25.** Moving from whole abstracts to overlapping windows changed Hit@1 from 0.7617 to 0.7305 and p95 from 6.32 to 8.28 ms.
- **LSA.** Moving from whole abstracts to overlapping windows changed Hit@1 from 0.1289 to 0.0312 and p95 from 14.37 to 15.25 ms.
- **BM25+LSA.** Moving from whole abstracts to overlapping windows changed Hit@1 from 0.332 to 0.2031 and p95 from 20.32 to 26.63 ms.

The pool contains short scientific abstracts and title queries, which often share distinctive technical terms. A system that wins here could still fail on a paraphrased research question, or retrieve a related paper that these exact-ID labels count as wrong. To test that claim would require independent question-to-passage judgments. These public results do not validate any employer's internal performance figures.

Cost is modeled at $0.10 per busy worker-hour using mean query latency and excludes indexing and idle time. Actual API charges were zero. [Protocol and reproduction command](README.md) · [Per-query top ten and timing](runs.csv) · [OGB data source](https://ogb.stanford.edu/docs/nodeprop/#ogbn-arxiv)
