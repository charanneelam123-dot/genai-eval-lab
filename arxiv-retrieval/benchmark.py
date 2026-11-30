# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["numpy==2.1.2", "scipy==1.14.1", "scikit-learn==1.5.2", "threadpoolctl==3.5.0"]
# ///
"""Reproduce the arXiv known-paper retrieval benchmark."""
import csv
import hashlib
import io
import os
import platform
import random
import tarfile
import tempfile
import urllib.request
from pathlib import Path
from time import perf_counter

import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import CountVectorizer, TfidfTransformer
from sklearn.preprocessing import normalize
from sklearn.random_projection import SparseRandomProjection
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parent
SOURCE = "https://snap.stanford.edu/ogb/data/misc/ogbn_arxiv/titleabs.tsv.gz"
DIGEST = "7bce99ab3e1604277f12dd49f6e17a0d89867b29ea152f072c0e709ae0bc8ed7"
MODES = ("BM25", "LSA", "RP", "BM25+LSA", "BM25+RP", "BM25+LSA/bigrams", "BM25+LSA/coverage")


def papers():
    path = Path(tempfile.gettempdir()) / "ogb-titleabs.tsv.gz"
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            urllib.request.urlretrieve(SOURCE, tmp_path)
            if hashlib.file_digest(tmp_path.open("rb"), "sha256").hexdigest() != DIGEST:
                raise ValueError("Download checksum mismatch")
            os.replace(tmp_path, path)
        finally:
            tmp_path.unlink(missing_ok=True)
    with path.open("rb") as handle:
        assert hashlib.file_digest(handle, "sha256").hexdigest() == DIGEST
    corpus = []
    seen = set()
    with tarfile.open(path, "r:gz") as archive:
        for line in io.TextIOWrapper(archive.extractfile("titleabs.tsv"), encoding="utf8"):
            fields = line.strip().split("\t", 2)
            if len(fields) != 3:
                continue
            pid, title, abstract = fields
            if pid.isdigit() and pid not in seen and len(title.split()) >= 4 and len(abstract.split()) >= 40:
                corpus.append((pid, title, abstract))
                seen.add(pid)
            if len(corpus) == 50000:
                break
    assert len(corpus) == 50000
    return corpus


def index(corpus, layout):
    chunks, owners = [], []
    for i, (_, _, abstract) in enumerate(corpus):
        words = abstract.split()
        starts = [0] if layout == "whole" else range(0, max(1, len(words)-16), 80)
        for start in starts:
            chunks.append(abstract if layout == "whole" else " ".join(words[start:start+96]))
            owners.append(i)
    vocab = CountVectorizer(dtype=np.float32, min_df=2)
    counts = vocab.fit_transform(chunks)
    tfidf = TfidfTransformer(sublinear_tf=True)
    weighted = tfidf.fit_transform(counts)
    models = {}
    for name, model in [("LSA", TruncatedSVD(96, n_iter=5, random_state=42)),
                        ("RP", SparseRandomProjection(96, dense_output=True, random_state=42))]:
        models[name] = (model, normalize(model.fit_transform(weighted)))
    lengths = np.asarray(counts.sum(axis=1)).ravel()
    norm = 1.2 * (.25 + .75 * lengths / lengths.mean())
    bm = counts.tocoo()
    df = np.bincount(bm.col, minlength=counts.shape[1])
    idf = np.log1p((len(chunks)-df+.5)/(df+.5))
    bm.data = (idf[bm.col]*2.2*bm.data/(bm.data+norm[bm.row])).astype(np.float32)
    postings = bm.tocsc()
    owners = np.array(owners)

    def rank(scores):
        doc_scores = np.maximum.reduceat(scores, boundaries)
        # Stable ID order resolves equal scores.
        return np.argsort(-doc_scores, kind="stable")[:100]

    boundaries = np.flatnonzero(np.r_[True, np.diff(owners) != 0])

    def search(title, mode):
        q = vocab.transform([title])
        lists = []
        if "BM25" in mode:
            scores = np.zeros(len(chunks), dtype=np.float32)
            for term in q.indices:
                lo, hi = postings.indptr[term:term+2]
                scores[postings.indices[lo:hi]] += postings.data[lo:hi]
            lists.append(rank(scores))
        for name, (model, vectors) in models.items():
            if name in mode:
                query = normalize(model.transform(tfidf.transform(q)))
                lists.append(rank(vectors @ query.ravel()))
        if len(lists) == 1:
            return lists[0][:10]
        fused = {}
        for hits in lists:
            for pos, doc in enumerate(hits):
                fused[doc] = fused.get(doc, 0) + 1/(61+pos)
        candidates = sorted(fused, key=lambda d: (-fused[d], d))[:30]
        if "/" in mode:
            tokens = vocab.build_tokenizer()
            def features(s):
                words = tokens(s.lower())
                return set(zip(words, words[1:])) if mode.endswith("bigrams") else set(words)
            target = features(title)
            def score(doc):
                overlap = len(target & features(corpus[doc][2])) / max(1, len(target))
                return fused[doc] + .02*overlap
            candidates.sort(key=score, reverse=True)
        return candidates[:10]
    return search, len(chunks)


def run():
    corpus = papers()
    queries = random.Random(173).sample(range(len(corpus)), 256)
    rows, results = [], []
    for layout in ("whole", "window"):
        search, chunks = index(corpus, layout)
        for mode in MODES:
            search(corpus[0][1], mode)
            timings, ranks = [], []
            for doc in queries:
                pid, title, _ = corpus[doc]
                start = perf_counter()
                hits = list(search(title, mode))
                ms = (perf_counter()-start)*1000
                rank = hits.index(doc)+1 if doc in hits else 0
                rows.append([layout, mode, pid, rank, round(ms,4), " ".join(corpus[i][0] for i in hits)])
                timings.append(ms)
                ranks.append(rank)
            avg = np.mean(timings)
            results.append([layout, chunks, mode, round(np.mean(np.array(ranks)==1),4),
                            round(np.mean(np.array(ranks)>0),4), round(np.mean([1/r if r else 0 for r in ranks]),4),
                            round(np.median(timings),2), round(np.percentile(timings,95),2), round(avg/3600000*.10,10)])
    for filename, header, records in [
        ("runs.csv","layout,method,query_mag_id,rank_at_10,latency_ms,top10_mag_ids",rows),
        ("leaderboard.csv","layout,chunks,method,hit1,hit10,mrr10,p50_ms,p95_ms,modeled_usd_query",sorted(results,key=lambda r:-r[5]))]:
        with (ROOT/filename).open("w",newline="",encoding="utf8") as handle:
            writer = csv.writer(handle)
            writer.writerow(header.split(","))
            writer.writerows(records)
    print(platform.platform(), platform.processor(), results, flush=True)


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        run()
