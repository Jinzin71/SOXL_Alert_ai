# INVALID run — do not use its results

Run `P5-20261104T071706Z-07ec318b` (commit fe38b50) is invalid. Found 2026-11-04 when reading its
summary: `logreg_all` scored PR-AUC 0.347 / ROC 0.509 on barrier_fixed h3 up, where Phase 3 had
0.509 on the same target, while the feature-free naive baseline looked strong.

**Cause.** The nested folds hold positions into the target rows (development rows with a known
label, starting 2010-09-15), but the code indexed the full feature frame (starting 2010-03-11, 130
warm-up sessions earlier) with those positions (`X.iloc[positions]`). Every model therefore saw the
features of the session 130 rows earlier than its label. Naive, which reads no features, was
unaffected, which is why it looked strong.

**What it did not do.** The shift points to the past: the latest feature date read was 2023-06-09,
and labels came from development rows only. The final OOS period was not read.

**Fix** (next commit): features are aligned to the target rows (`nested.aligned`), every function
refuses an unaligned frame, and two tests guard it: one refuses the full frame, one reproduces
Phase 3's yearly `logreg_all` PR-AUC exactly on the real data (8 of 8 outer years). The run is kept
here, unchanged, as an audit record; `report_INVALID.md` is the report it produced.
