"""Data firewall for follow-up studies (Phase 8C, approval D; reports/phase8_data_firewall_plan.md).

A study (e.g. ``S2``) is described by ``config/studies/<ID>.yaml`` and keeps its records under
``experiments/<ID>/``. Every step that touches data is gated by a committed approval record
(``experiments/<ID>/approvals.json``) and logged in an append-only, hash-chained access log:

- development data (approval F)            -> ``context.StudyContext.load_development``
- evaluation store collection (approval H) -> ``data.store.sync_eval_store``
- sample counter (approval I, per checkpoint) -> ``gate.sample_gate``
- registration (approval G), approval phrase and evaluation (approval J) -> ``evaluator``

The T7 study (``experiments/oos``, ``final/oos.py``, ``research/periods.py``) is not changed and is
only read to verify that its records are untouched.
"""
