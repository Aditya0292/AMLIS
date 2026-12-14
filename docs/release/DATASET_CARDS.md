# DATASET CARDS

[REPO] [TAT-QA](https://github.com/NExTplusplus/TAT-QA), Zhu et al., CC BY 4.0, revision 870accc41953dcde885aabeb963d94aabdc0fbc3. Original train 2,201 documents / 13,215 questions and dev 278 / 1,668. Repeated normalized question occurrences 584 and 22 respectively. 95 distinct shared question keys. Casefold and tokenize words, exclude train keys from dev, require paragraph labels and retain first eligible occurrence per key. Test untouched. Near-duplicates and foundation-model exposure unmeasured. See docs/benchmarks/tatqa_retrieval.py for split digests.

[REPO] Private Massive SPY history restricted to [two snapshots](../data/DATA_QUALITY_REPORT.md). No supervised labels, model training, hosted inference or historical returns computed. Synthetic SPY fixtures remain separate.
