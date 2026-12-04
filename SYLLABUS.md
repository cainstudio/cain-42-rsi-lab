# Syllabus — 8 to 14 hours

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**

## Module 0 — How a bundle works (30 min)

Open one bundle: `e356-superorganism-name-2026-11-26` in the atlas. Identify:

1. the preregistration and its SHA-256;
2. the rows file;
3. the run report and its verdict;
4. the limitations file;
5. the manifest and Merkle root;
6. the standalone verifier.

Run `python3 verify_all.py e356`. Then answer: **what does the seal prove, and what does it not?** (If you answer "that the claim is true", reread `LIMITS.md`.)

## Module 1 — Decidability (2 h)

**Question:** were the line's claims testable at the n used?

Open `notebooks/01_decidability.ipynb`. Recompute 50 contrasts. Then:

- Count how many have MDE > SESOI. Expected ~40/50.
- Count the classes. Expected 13 CONFIRMED, 28 UNDERPOWERED, 4 IDENTICAL, 4 INFORMATIVE_NULL, 1 BELOW_SESOI.
- Explain why "80% underpowered" and "56% classed UNDERPOWERED" are both true.
- Pick five contrasts and compute the n needed for 80% power at SESOI.

**Falsifier:** if you find a published classification that does not follow from its rows.

## Module 2 — Inheritance (2 h)

**Question:** does an inherited improvement beat starting over?

Recompute the PRS-1 contrasts. Then read `data/prs_report.json`:

- What is the frozen baseline?
- What does the random-generalisation control show?
- Which of the four PRS-1 contrasts are decision-grade?

**Write:** the strongest sentence the data supports, and the strongest sentence it does not.

## Module 3 — Memory (2 h)

**Question:** what does one governed memory buy?

Recompute KSR-34's arms. Then compare `KSR34` vs `KSR34_NO_MEMORY`, `FROZEN`, `MULTI_LINEAGE`, and `POISON_TRUST` vs `POISON_VERIFIED`.

Find the equal-content control in E424-N or E425-L. **Does the colony raise the ceiling, or remove a content boundary?**

## Module 4 — Poison and transfer (2 h)

**Question:** where does the line fail?

Recompute E155's confirmation arms and XLT-1's held-out arms. Both are negative. Write the number that makes each negative.

**Falsifier:** a successful transfer or a general superorganism result that survives the same controls.

## Module 5 — Allocation (2 h)

**Question:** where should the next experiment go?

Recompute DG7 and CSP-2. Build a regime × policy table. Find:

- the cell where `decide` wins;
- a regime where `halving` wins;
- true findings per 1,000 evaluations.

Read CSP-3. **Why does the advantage disappear at the 0.10 boundary?** What does that imply for the next study's SESOI?

## Module 6 — Evaluator integrity (1.5 h)

**Question:** would our own tests catch a defect?

Recompute SIA-19V. Then:

- fraction of harmful mutants that survived;
- what the repaired suite changed;
- why a mutation score is not a proof.

Read `sia20m-guard-audit` in the atlas: the gate certified `Path.unlink` as safe. What class of bug did that miss?

## Module 7 — Design one (1 h)

Write a preregistration for a study you would run. It must state:

- the claim and the **falsifier**;
- the paired unit and the SESOI;
- the MDE at the planned n and the n required for 80% power;
- the controls (random, compute-matched, cold start);
- the four-outcome rule: CONFIRMED / INFORMATIVE_NULL / UNDERPOWERED / NEGATIVE.

Use `labkit.paired` and the MDE formula in the notebook. A preregistration without an MDE is not admissible in this lab.

## Module 8 — Run the new experiments (2 h)

- Read `experiments/exp1/README.md` and reproduce the 20,000 rows.
- Read `experiments/exp2/README.md`; explain why curation failed.
- Read `experiments/exp3/README.md`: a held-out admission signal repairs an incomplete library to 1.000 and beats double compute.
- Inspect `experiments/exp3/LOOP_AUDIT.json`: FALSEWORK grade, the independent witness, and the signature. Then propose EXP-4 for changing vocabulary.

## Suggested 3-day schedule

- **Day 1:** modules 0–2 (4.5 h).
- **Day 2:** modules 3–5 (6 h).
- **Day 3:** module 6, design one, and one falsification attempt (3 h).

**AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL**
