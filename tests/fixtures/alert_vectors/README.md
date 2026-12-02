# Bear alert answer vectors (decision record 38)

Copied unchanged from `Jinzin71/dp_indicator_lab` branch `ccr-91aa1e17-fzp4to` (commit `99cf1fe`):
- `a2_minhold10_2011_latest.csv` = `outputs/alert_vectors/a2_minhold10_2011_latest.csv`
  (sessions 2011-01-03..2026-12-01; inputs = Yahoo QQQ daily close, split-adjusted and not dividend-adjusted;
  `state` = the alert for `valid_for_session` from bars through `asof_bar_date`; `research_state_on` = the
  research series r7signals.warn_series('A2:minhold10'), empty for the last row).
- `alert_signal_schema.json` = `outputs/alert_signal_schema.json` (schema 1.0).

Yahoo data, personal research only, no redistribution. Thresholds and definitions are changed only in
dp_indicator_lab, never here.
