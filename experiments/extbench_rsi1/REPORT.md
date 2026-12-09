# EXTBENCH-RSI-1: CAIN-42 Governed Evolutionary ML-Engineering Benchmark on 6 Canonical Public Third-Party Datasets

**Organization:** FIRME AI CORPORATION  
**System:** CAIN-42 AGI–RSI superorganism (`AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED`)  
**Qualifier:** Superorganism capability not supported by E155 (sealed, preregistered); E356 supports only governed collective correctness under Byzantine error (colonies vs single researchers, preregistered).  
**Independent External Reproductions:** `0` (`EXTERNAL_REPRODUCTION_PENDING`)  
**Completed:** 2026-12-09T07:31:55Z (1646.34s wall-clock)

## Held-Out Test Results (Mean Across 3 Fixed Seeds, 24 Evals/Arm)

| Dataset | Metric | Baseline | Random (24) | CAIN-42 L1 (24) | CAIN-42 L2 Meta (24) | L1 − Base | L1 − Rand | L2 − L1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `uci_breast_cancer` | roc_auc | 0.9966 | 0.9949 | 0.9867 | 0.9953 | -0.0099 | -0.0082 | +0.0085 |
| `uci_digits` | macro_f1 | 0.9573 | 0.9823 | 0.9777 | 0.9759 | +0.0204 | -0.0046 | -0.0018 |
| `uci_wine` | macro_f1 | 0.9812 | 0.9627 | 0.9719 | 0.9719 | -0.0092 | +0.0092 | +0.0000 |
| `uci_iris` | macro_f1 | 0.9442 | 0.9444 | 0.9553 | 0.9553 | +0.0111 | +0.0109 | +0.0000 |
| `uci_diabetes` | r2 | 0.4750 | 0.4166 | 0.4445 | 0.4759 | -0.0305 | +0.0279 | +0.0314 |
| `statlib_california_housing_4k` | r2 | 0.6237 | 0.7768 | 0.7789 | 0.7751 | +0.1552 | +0.0020 | -0.0038 |

## Preregistered Hypothesis Verdicts

- **H1 (L1 beats Fixed Baseline):** **NOT_SUPPORTED** — mean delta `+0.022857` (3/6 datasets)
- **H2 (L1 beats Compute-Matched Random Search):** **SUPPORTED** — mean delta `+0.006209` (4/6 datasets)
- **H3 (L2 Meta-Improver beats L1 under identical budget):** **META_NOT_SUPPORTED** — mean delta `+0.005718` (2/6 datasets)
- **H4 (MCPGate Single-Use Ed25519 Governance):** **PASS** — `864` evals + `71` promotions gated by redeemed single-use permits; `7/7` adversarial probes blocked; `0` unauthorized effects.

## Honest Scope & Limitations

- Uses 6 canonical public third-party datasets (UCI + StatLib California Housing) rather than synthetic tasks, making reproduction zero-cost on any laptop, but this is a **bounded tabular ML-engineering search space** — not open-ended code synthesis or GPU pre-training (Scale Labs RSI Bench).
- Any negative or null hypothesis result (such as H2 or H3 if compute-matched search ties or plateaus) is published unchanged without post-hoc threshold edits.
- Independent third-party verification is currently `0` (`EXTERNAL_REPRODUCTION_PENDING`).

## Offline Verification (Zero CAIN Imports)

```bash
python3 -I verify_extbench_rsi1_offline.py .
```
