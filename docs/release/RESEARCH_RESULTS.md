# RESEARCH RESULTS

[REPO] 2026-12-14 offline TAT-QA paragraph retrieval, 842 eligible dev questions from original dev, train used for exclusion and supervised weights. No API calls, cash fees, market window or final-test access. Candidate set is only the supplied document. Recall averages the fraction of annotated paragraphs retrieved per question. MRR uses the first annotated match.

|Method|Recall@1|Recall@3|MRR|
|---|---:|---:|---:|
|Word overlap|0.638361|0.887173|0.781732|
|BM25|0.680523|0.912708|0.808680|
|Logistic rerank|0.680523|0.910333|0.808808|

BM25 improved Recall@1 by 4.22 percentage points over overlap. Logistic reranking tied BM25 at rank one and retrieved slightly less evidence at three. No promotion. Descriptive dev results only. No claims of statistical significance, answer correctness, temporal generalization, LLM benefit or trading outcomes. See artifacts/data/manifests/tatqa*.json and [baseline failures](../engineering/BASELINE_METRICS.md).
