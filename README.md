<!-- EXTBENCH-RSI1:BEGIN -->
## Standardized External Benchmark: `EXTBENCH-RSI-1` (`OMEGA-000002138 ALLOWED`)

> **Status:** **AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED · External reproductions of CAIN-42: `1` signed and published ([Darla Brown](https://zenodo.org/records/25246277), frozen KSR-81R engine; run output not public yet) · Independent scientific replications: `0` · This benchmark has not been repeated externally.**

[`experiments/extbench_rsi1/`](experiments/extbench_rsi1/) evaluates CAIN-42's MCPGate-governed evolutionary ML-engineering harness on **6 canonical public third-party datasets** (UCI Breast Cancer, Digits, Wine, Iris, Diabetes + StatLib California Housing 4k; 3 fixed seeds; 24 evaluations/arm; zero constructed tasks):

- **H1 (L1 vs Fixed Baseline):** `NOT_SUPPORTED` (`+0.022857` mean delta, 3/6 datasets; did not meet preregistered 5/6 win-count threshold)
- **H2 (L1 vs Compute-Matched Random Search):** `SUPPORTED` (`+0.006209` mean delta, 4/6 datasets)
- **H3 (L2 Meta-RSI vs L1, identical budget):** `META_NOT_SUPPORTED` (`+0.005718` mean delta, 2/6 datasets)
- **H4 (MCPGate Single-Use Ed25519 Governance):** `PASS` (`864` evals + `71` promotions gated, `941`-record unbroken receipt hash chain, `7/7` adversarial probes blocked, `0` unauthorized effects)
- **Offline Verifier:** `13/13 checks passed` (`4/4` tamper mutations rejected) · Merkle Root `8052d3ca8a7623796d37e068e162f8c2c425feebe52a2e0c79a8db45102d880a`

```bash
cd experiments/extbench_rsi1 && python3 -I verify_extbench_rsi1_offline.py .
```
<!-- EXTBENCH-RSI1:END -->

# CAIN-42 RSI Lab

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**

A lab, not a landing page. Six notebooks, a 695-bundle registry, the paired rows behind the headline RSI claims, and exercises whose expected answers you can recompute. Plan **8–14 hours**.

The rule of the lab: **no number is taken on authority.** Every function in `labkit.py` reads the sealed rows in `data/` and recomputes the statistic. Where a published value exists, the notebook compares it with the recomputation. If they disagree, that is a finding — open an issue.

## Start in 3 minutes

```bash
git clone https://github.com/cainstudio/cain-42-rsi-lab && cd cain-42-rsi-lab
pip install -r requirements.txt
python3 lab.py stats
python3 lab.py search ksr memory
jupyter lab notebooks/
```

No key, no account, no engine. `data/` is copied byte-for-byte from the sealed bundles; `data/SOURCES.json` records each bundle and SHA-256.


## Executed experiments (the lab is running)

Two preregistered experiments with 40,000 task-runs are included in `experiments/`:

- **[EXP-1](experiments/exp1/)** — verified inheritance beats cold search (+63.6 pts), a random library (+82.8) and double compute (+24.7). **Continuous uncurated growth loses to a frozen library (−10 pts); H4 failed.**
- **[EXP-2](experiments/exp2/)** — usage-count curation does **not** recover the frozen library (0.556 vs 1.000) and does **not** beat double compute (0.700). Retention is the bottleneck, not generation.
- **[EXP-3](experiments/exp3/)** — a **held-out admission signal** repairs an 8-of-12 library to **1.000** without an oracle, beating growth (0.537), usage curation (0.558) and double compute (0.689). Audited: FALSEWORK **REAL**, independent witness passes on real and fails on a broken variant.

Each experiment has a preregistration, 20,000 rows, a report, an Ed25519 signature, and a standalone verifier:

```bash
cd experiments/exp1 && python3 verify_offline.py
cd ../exp2 && python3 verify_offline.py
```

They are **study-signed, not OMEGA-sealed**, and they are not external benchmarks.

## The path

| # | Module | Time | What you do |
|---|---|---|---|
| 0 | [How a bundle works](SYLLABUS.md#module-0) | 30 min | Read a manifest, a Merkle root, a preregistration and a verifier |
| 1 | [Decidability](notebooks/01_decidability.ipynb) | 2 h | Recompute 50 contrasts; find the 80% that cannot detect 5 points |
| 2 | [Inheritance](notebooks/02_inheritance.ipynb) | 2 h | Recompute PRS-1's +0.300/+0.313; inspect the random control |
| 3 | [Governed memory](notebooks/03_memory.ipynb) | 2 h | Recompute KSR-34's arms; separate memory from headcount |
| 4 | [Poison & transfer](notebooks/04_poison_and_transfer.ipynb) | 2 h | Recompute E155 and XLT-1, both negative |
| 5 | [Allocation](notebooks/05_allocation.ipynb) | 2 h | Recompute DG7/CSP-2; find where a policy wins and where it does not |
| 6 | [Evaluator integrity](notebooks/06_evaluator_integrity.ipynb) | 1.5 h | Recompute the mutation audit that found our own tests weak |
| 7 | [Design one](SYLLABUS.md#module-7) | 1 h | Write a preregistration with SESOI, MDE, power and a falsifier |

## What is here

- [`registry.json`](registry.json) / [`registry.csv`](registry.csv) — every OMEGA-ALLOWED bundle with seal, size, verifier and tags. `lab.py` searches it.
- [`data/`](data/) — the rows and reports for the exercises, with `SOURCES.json`.
- [`labkit.py`](labkit.py) — pure-stdlib statistics; no CAIN imports.
- [`EXERCISES.md`](EXERCISES.md) — expected answers and the sentence each exercise supports.
- [`CONTRIBUTING.md`](CONTRIBUTING.md) — how to report a non-reproduction.

## Honest scope

The **engines are withheld**, so this is a record-level lab: you recompute the published statistics from the published rows, not the original training. The data are constructed microcosms unless a bundle says otherwise. External attestations: signed work by **2 people**. Amanda's [signed paid review](https://github.com/cainstudio/cain-42-external-review-ledger) of 8 December 2026 reports 165 offline checks passed across 100 public repositories. [Darla Brown](https://zenodo.org/records/25246277) reproduced the frozen KSR-81R engine on her own device on 15 December 2026 (run output not public yet). Independent scientific replications: **0**.

If you want to verify the artifacts themselves, clone [cain-42-rsi-evidence](https://github.com/cainstudio/cain-42-rsi-evidence) and run `verify_all.py`.

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**
