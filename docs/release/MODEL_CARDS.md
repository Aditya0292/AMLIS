# MODEL CARDS

[REPO] docs/benchmarks/tatqa_ranker.py trained scikit-learn 1.8.0 logistic regression, seed 17, on 7,017 distinct eligible train questions, 33,311 pairs including 7,245 positives. Input features are reciprocal within-document BM25 rank, overlap fractions for question and passage, and a shared digit-token indicator. Dev evaluation only. Weight digest 0e47956493c0098c65af1db49fc813d4da7521f69fad6217771c68e311c39df6. Local offline experiment only.

[REPO] Prior synthetic models remain unchanged. See docs/benchmarks/tier7-h9.md for Laya fixture measurements and docs/benchmarks/tier4-h7.md for failed routing. No real-market certification or new transformer fine-tuning.
