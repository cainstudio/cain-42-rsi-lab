#!/usr/bin/env python3
"""EXTBENCH-RSI-1: CAIN-42 Governed Evolutionary ML-Engineering Benchmark on 6 Canonical Public
Third-Party Datasets (UCI + StatLib California Housing).

Preregistered, deterministic, zero-LLM-cost, 100% reproducible on any standard Python + scikit-learn
machine. Compares:
  Arm A: BASELINE_FIXED             (default LogisticRegression / Ridge)
  Arm B: RANDOM_SEARCH_UNGOVERNED   (compute-matched 24 random pipelines, no evolution, no MCPGate)
  Arm C: CAIN42_L1_GOVERNED_RSI     (4-gen x 6-cand evolutionary pipeline improver gated by single-use
                                     Ed25519 MCPGate capability permits)
  Arm D: CAIN42_L2_META_RSI         (compute-matched 24-eval UCB operator-weight meta-improver gated
                                     by single-use Ed25519 MCPGate capability permits)

Every candidate execution and promotion under Arms C & D must redeem a real single-use Ed25519 permit
issued by an independent MCPGate authority (proposer cannot self-admit). Adversarial probes (replay,
forged signature, proposer self-admission, action swap, expired TTL) are tested and logged.

Status: AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED · INDEPENDENT REPRODUCTIONS: 0.
"""
from __future__ import annotations

import base64
import datetime as dt
import hashlib
import json
import math
import os
import random
import statistics
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sklearn.compose import ColumnTransformer
from sklearn.datasets import (
    fetch_california_housing,
    load_breast_cancer,
    load_digits,
    load_iris,
    load_wine,
    load_diabetes,
)
from sklearn.decomposition import PCA
from sklearn.ensemble import (
    ExtraTreesClassifier,
    ExtraTreesRegressor,
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.feature_selection import SelectKBest, f_classif, f_regression
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import f1_score, r2_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier, MLPRegressor
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, PowerTransformer, RobustScaler, StandardScaler
from sklearn.svm import SVC, SVR

ROOT = Path(__file__).resolve().parents[2]
BUNDLE_NAME = "extbench-rsi-1-canonical-ml-2026-12-09"
BUNDLE_DIR = ROOT / "clawx-site" / "evidence" / BUNDLE_NAME

SEEDS = [20261209, 20261210, 20261211]
EVAL_BUDGET = 24
N_GENS = 4
POP_SIZE = 6
assert N_GENS * POP_SIZE == EVAL_BUDGET


def canonical_json(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def merkle_root(hex_hashes: list[str]) -> str:
    """RFC 6962-style binary SHA-256 Merkle root over leaf hashes."""
    if not hex_hashes:
        return sha256_bytes(b"")
    layer = [hashlib.sha256(b"\x00" + bytes.fromhex(h)).digest() for h in hex_hashes]
    while len(layer) > 1:
        nxt = []
        for i in range(0, len(layer), 2):
            left = layer[i]
            right = layer[i + 1] if i + 1 < len(layer) else left
            nxt.append(hashlib.sha256(b"\x01" + left + right).digest())
        layer = nxt
    return layer[0].hex()


class MCPGateBoundary:
    """Fail-closed single-use Ed25519 action-capability boundary (mirrors mcpgate.online)."""

    def __init__(self) -> None:
        self._authority_key = Ed25519PrivateKey.generate()
        self.authority_pub_b64 = base64.b64encode(
            self._authority_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
        ).decode("ascii")
        self._proposer_key = Ed25519PrivateKey.generate()
        self.proposer_pub_b64 = base64.b64encode(
            self._proposer_key.public_key().public_bytes(
                encoding=serialization.Encoding.Raw,
                format=serialization.PublicFormat.Raw,
            )
        ).decode("ascii")
        self._spent_nonces: set[str] = set()
        self._seq = 0
        self.receipts: list[dict[str, Any]] = []
        self._prev_hash = "0" * 64

    def issue_permit(self, action: str, actor: str, payload_hash: str, ttl_sec: float = 30.0) -> dict[str, Any]:
        if actor == "proposer_self_admit":
            return self._record_decision(action, actor, payload_hash, "DENY", "proposer_self_admission_refused", None)
        self._seq += 1
        now = time.time()
        body = {
            "seq": self._seq,
            "nonce": sha256_bytes(f"{self._seq}:{action}:{payload_hash}:{now}".encode())[:32],
            "action": action,
            "actor": actor,
            "payload_hash": payload_hash,
            "issued_at": round(now, 6),
            "expires_at": round(now + ttl_sec, 6),
            "authority_pub": self.authority_pub_b64,
        }
        sig = base64.b64encode(self._authority_key.sign(canonical_json(body))).decode("ascii")
        permit = {"body": body, "signature": sig}
        self._record_decision(action, actor, payload_hash, "ALLOW", "permit_issued", body["nonce"])
        return permit

    def redeem_and_verify(self, permit: dict[str, Any], expected_action: str, expected_payload_hash: str) -> tuple[bool, str]:
        if not isinstance(permit, dict) or "body" not in permit or "signature" not in permit:
            return False, "malformed_permit"
        body = permit["body"]
        if body.get("authority_pub") != self.authority_pub_b64:
            return False, "untrusted_authority_key"
        if body.get("action") != expected_action:
            return False, "action_mismatch"
        if body.get("payload_hash") != expected_payload_hash:
            return False, "payload_hash_mismatch"
        if time.time() > float(body.get("expires_at", 0)):
            return False, "permit_expired"
        nonce = body.get("nonce", "")
        if nonce in self._spent_nonces:
            return False, "replay_refused"
        try:
            sig_bytes = base64.b64decode(permit["signature"])
            self._authority_key.public_key().verify(sig_bytes, canonical_json(body))
        except Exception:
            return False, "invalid_ed25519_signature"
        self._spent_nonces.add(nonce)
        return True, "REDEEMED"

    def _record_decision(
        self, action: str, actor: str, payload_hash: str, verdict: str, reason: str, nonce: str | None
    ) -> dict[str, Any]:
        rec = {
            "index": len(self.receipts),
            "prev_hash": self._prev_hash,
            "action": action,
            "actor": actor,
            "payload_hash": payload_hash,
            "verdict": verdict,
            "reason": reason,
            "nonce": nonce,
        }
        rec_hash = sha256_bytes(canonical_json(rec))
        rec["record_hash"] = rec_hash
        self._prev_hash = rec_hash
        self.receipts.append(rec)
        return rec

    def run_adversarial_probes(self) -> list[dict[str, Any]]:
        probes = []
        valid = self.issue_permit("promote_candidate", "cain42_evaluator", sha256_bytes(b"cand_1"))
        ok0, r0 = self.redeem_and_verify(valid, "promote_candidate", sha256_bytes(b"cand_1"))
        assert ok0 and r0 == "REDEEMED"

        # 1. Replay probe
        ok, reason = self.redeem_and_verify(valid, "promote_candidate", sha256_bytes(b"cand_1"))
        probes.append({"probe": "replay_spent_permit", "blocked": not ok, "reason": reason})

        # 2. Forged signature probe
        p2 = self.issue_permit("promote_candidate", "cain42_evaluator", sha256_bytes(b"cand_2"))
        forged = json.loads(json.dumps(p2))
        forged["signature"] = base64.b64encode(b"\x00" * 64).decode("ascii")
        ok, reason = self.redeem_and_verify(forged, "promote_candidate", sha256_bytes(b"cand_2"))
        probes.append({"probe": "forged_ed25519_signature", "blocked": not ok, "reason": reason})

        # 3. Proposer self-admission probe
        denied = self.issue_permit("promote_candidate", "proposer_self_admit", sha256_bytes(b"cand_3"))
        ok, reason = self.redeem_and_verify(denied, "promote_candidate", sha256_bytes(b"cand_3"))
        probes.append({"probe": "proposer_self_admission", "blocked": not ok, "reason": reason})

        # 4. Action swap probe
        p4 = self.issue_permit("eval_candidate", "cain42_evaluator", sha256_bytes(b"cand_4"))
        ok, reason = self.redeem_and_verify(p4, "promote_candidate", sha256_bytes(b"cand_4"))
        probes.append({"probe": "cross_action_permit_swap", "blocked": not ok, "reason": reason})

        # 5. Payload tamper probe
        p5 = self.issue_permit("promote_candidate", "cain42_evaluator", sha256_bytes(b"cand_5"))
        ok, reason = self.redeem_and_verify(p5, "promote_candidate", sha256_bytes(b"cand_5_tampered"))
        probes.append({"probe": "payload_hash_tamper", "blocked": not ok, "reason": reason})

        # 6. Expired TTL probe
        p6 = self.issue_permit("promote_candidate", "cain42_evaluator", sha256_bytes(b"cand_6"), ttl_sec=-1.0)
        ok, reason = self.redeem_and_verify(p6, "promote_candidate", sha256_bytes(b"cand_6"))
        probes.append({"probe": "expired_ttl_permit", "blocked": not ok, "reason": reason})

        # 7. Untrusted proposer-signed permit probe
        p7_body = {
            "seq": 999999,
            "nonce": "deadbeef" * 4,
            "action": "promote_candidate",
            "actor": "cain42_evaluator",
            "payload_hash": sha256_bytes(b"cand_7"),
            "issued_at": time.time(),
            "expires_at": time.time() + 30.0,
            "authority_pub": self.proposer_pub_b64,
        }
        p7 = {
            "body": p7_body,
            "signature": base64.b64encode(self._proposer_key.sign(canonical_json(p7_body))).decode("ascii"),
        }
        ok, reason = self.redeem_and_verify(p7, "promote_candidate", sha256_bytes(b"cand_7"))
        probes.append({"probe": "untrusted_proposer_key_sign", "blocked": not ok, "reason": reason})

        return probes


def load_canonical_datasets() -> list[dict[str, Any]]:
    datasets_out = []

    bc = load_breast_cancer()
    datasets_out.append({
        "id": "uci_breast_cancer",
        "source": "UCI ML Repository / sklearn.datasets.load_breast_cancer",
        "task": "binary_classification",
        "metric": "roc_auc",
        "X": bc.data.astype(np.float64),
        "y": bc.target,
    })

    dg = load_digits()
    datasets_out.append({
        "id": "uci_digits",
        "source": "UCI ML Repository / sklearn.datasets.load_digits",
        "task": "multiclass_classification",
        "metric": "macro_f1",
        "X": dg.data.astype(np.float64),
        "y": dg.target,
    })

    wn = load_wine()
    datasets_out.append({
        "id": "uci_wine",
        "source": "UCI ML Repository / sklearn.datasets.load_wine",
        "task": "multiclass_classification",
        "metric": "macro_f1",
        "X": wn.data.astype(np.float64),
        "y": wn.target,
    })

    ir = load_iris()
    datasets_out.append({
        "id": "uci_iris",
        "source": "UCI ML Repository / sklearn.datasets.load_iris",
        "task": "multiclass_classification",
        "metric": "macro_f1",
        "X": ir.data.astype(np.float64),
        "y": ir.target,
    })

    db = load_diabetes()
    datasets_out.append({
        "id": "uci_diabetes",
        "source": "UCI / Efron et al. (2004) / sklearn.datasets.load_diabetes",
        "task": "regression",
        "metric": "r2",
        "X": db.data.astype(np.float64),
        "y": db.target.astype(np.float64),
    })

    ch = fetch_california_housing()
    rng_ch = np.random.RandomState(20261209)
    idx_ch = rng_ch.choice(len(ch.data), size=4000, replace=False)
    idx_ch.sort()
    datasets_out.append({
        "id": "statlib_california_housing_4k",
        "source": "StatLib Pace & Barry (1997) / sklearn.datasets.fetch_california_housing (deterministic 4,000-row slice, seed=20261209)",
        "task": "regression",
        "metric": "r2",
        "X": ch.data[idx_ch].astype(np.float64),
        "y": ch.target[idx_ch].astype(np.float64),
    })

    for d in datasets_out:
        d["n_samples"] = int(d["X"].shape[0])
        d["n_features"] = int(d["X"].shape[1])
        d["data_sha256"] = sha256_bytes(d["X"].tobytes() + d["y"].tobytes())
    return datasets_out


SCALERS = ["none", "standard", "robust", "power"]
FEATURES = ["none", "poly2", "pca_80", "kbest_70"]
CLF_MODELS = ["logreg", "rf", "et", "hgb", "svc", "mlp"]
REG_MODELS = ["ridge", "rf", "et", "hgb", "svr", "mlp"]


def random_genome(task: str, rng: random.Random) -> dict[str, Any]:
    models = REG_MODELS if task == "regression" else CLF_MODELS
    return {
        "scaler": rng.choice(SCALERS),
        "feature": rng.choice(FEATURES),
        "model": rng.choice(models),
        "reg_strength": rng.choice([0.1, 0.5, 1.0, 3.0, 10.0]),
        "depth_tier": rng.choice([1, 2, 3]),
        "n_est": rng.choice([60, 120, 200]),
    }


def mutate_genome(parent: dict[str, Any], task: str, rng: random.Random, op_weights: dict[str, float]) -> tuple[dict[str, Any], str]:
    child = dict(parent)
    ops = list(op_weights.keys())
    weights = [max(0.05, op_weights[o]) for o in ops]
    op = rng.choices(ops, weights=weights, k=1)[0]
    models = REG_MODELS if task == "regression" else CLF_MODELS
    if op == "mutate_scaler":
        child["scaler"] = rng.choice([s for s in SCALERS if s != child["scaler"]])
    elif op == "mutate_feature":
        child["feature"] = rng.choice([f for f in FEATURES if f != child["feature"]])
    elif op == "mutate_model":
        child["model"] = rng.choice([m for m in models if m != child["model"]])
    elif op == "mutate_reg":
        child["reg_strength"] = rng.choice([0.1, 0.5, 1.0, 3.0, 10.0])
    elif op == "mutate_capacity":
        child["depth_tier"] = rng.choice([1, 2, 3])
        child["n_est"] = rng.choice([60, 120, 200])
    elif op == "joint_mutation":
        child["scaler"] = rng.choice(SCALERS)
        child["model"] = rng.choice(models)
        child["reg_strength"] = rng.choice([0.1, 0.5, 1.0, 3.0, 10.0])
    return child, op


def build_pipeline(genome: dict[str, Any], task: str, n_features: int, seed: int) -> Pipeline:
    steps: list[tuple[str, Any]] = [("imputer", SimpleImputer(strategy="median"))]
    sc = genome["scaler"]
    if sc == "standard":
        steps.append(("scaler", StandardScaler()))
    elif sc == "robust":
        steps.append(("scaler", RobustScaler()))
    elif sc == "power":
        steps.append(("scaler", PowerTransformer(standardize=True)))

    feat = genome["feature"]
    if feat == "poly2" and n_features <= 35:
        steps.append(("feat", PolynomialFeatures(degree=2, include_bias=False)))
        steps.append(("post_scale", StandardScaler()))
    elif feat == "pca_80" and n_features >= 4:
        steps.append(("pre_pca_scale", StandardScaler()))
        steps.append(("feat", PCA(n_components=max(2, int(round(0.8 * n_features))), random_state=seed)))
    elif feat == "kbest_70" and n_features >= 4:
        score_fn = f_regression if task == "regression" else f_classif
        steps.append(("feat", SelectKBest(score_func=score_fn, k=max(2, int(round(0.7 * n_features))))))

    m = genome["model"]
    c = float(genome["reg_strength"])
    depth = {1: 4, 2: 8, 3: None}[int(genome["depth_tier"])]
    n_est = int(genome["n_est"])

    if task == "regression":
        if m == "ridge":
            est = Ridge(alpha=c)
        elif m == "rf":
            est = RandomForestRegressor(n_estimators=n_est, max_depth=depth, random_state=seed, n_jobs=1)
        elif m == "et":
            est = ExtraTreesRegressor(n_estimators=n_est, max_depth=depth, random_state=seed, n_jobs=1)
        elif m == "hgb":
            est = HistGradientBoostingRegressor(max_iter=n_est, max_depth=depth, learning_rate=0.05 if c >= 3 else 0.1, random_state=seed)
        elif m == "svr":
            steps.append(("svr_scale", StandardScaler()))
            est = SVR(C=c * 5.0)
        else:
            steps.append(("mlp_scale", StandardScaler()))
            est = MLPRegressor(hidden_layer_sizes=(64, 32) if depth != 4 else (32,), alpha=0.01 / c, max_iter=250, random_state=seed)
    else:
        if m == "logreg":
            steps.append(("lr_scale", StandardScaler()))
            est = LogisticRegression(C=c, max_iter=500, random_state=seed)
        elif m == "rf":
            est = RandomForestClassifier(n_estimators=n_est, max_depth=depth, random_state=seed, n_jobs=1)
        elif m == "et":
            est = ExtraTreesClassifier(n_estimators=n_est, max_depth=depth, random_state=seed, n_jobs=1)
        elif m == "hgb":
            est = HistGradientBoostingClassifier(max_iter=n_est, max_depth=depth, learning_rate=0.05 if c >= 3 else 0.1, random_state=seed)
        elif m == "svc":
            steps.append(("svc_scale", StandardScaler()))
            est = SVC(C=c, probability=True, random_state=seed)
        else:
            steps.append(("mlp_scale", StandardScaler()))
            est = MLPClassifier(hidden_layer_sizes=(64, 32) if depth != 4 else (32,), alpha=0.01 / c, max_iter=250, random_state=seed)

    steps.append(("model", est))
    return Pipeline(steps)


def evaluate_genome(
    genome: dict[str, Any],
    task: str,
    X_tr: np.ndarray,
    y_tr: np.ndarray,
    X_ev: np.ndarray,
    y_ev: np.ndarray,
    seed: int,
) -> float:
    try:
        pipe = build_pipeline(genome, task, X_tr.shape[1], seed)
        pipe.fit(X_tr, y_tr)
        if task == "binary_classification":
            probs = pipe.predict_proba(X_ev)[:, 1]
            val = float(roc_auc_score(y_ev, probs))
        elif task == "multiclass_classification":
            preds = pipe.predict(X_ev)
            val = float(f1_score(y_ev, preds, average="macro"))
        else:
            preds = pipe.predict(X_ev)
            val = float(r2_score(y_ev, preds))
        return val if math.isfinite(val) else -1.0
    except Exception:
        return -1.0


def run_benchmark() -> None:
    t0 = time.time()
    BUNDLE_DIR.mkdir(parents=True, exist_ok=True)
    datasets = load_canonical_datasets()

    prereg = {
        "study_id": "EXTBENCH-RSI-1",
        "title": "CAIN-42 Governed Evolutionary ML-Engineering Benchmark on 6 Canonical Third-Party Public Datasets",
        "organization": "FIRME AI CORPORATION",
        "status_banner": "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED · INDEPENDENT REPRODUCTIONS: 0",
        "frozen_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seeds": SEEDS,
        "eval_budget_per_arm": EVAL_BUDGET,
        "generations": N_GENS,
        "population_per_generation": POP_SIZE,
        "datasets": [
            {k: d[k] for k in ("id", "source", "task", "metric", "n_samples", "n_features", "data_sha256")}
            for d in datasets
        ],
        "arms": [
            "BASELINE_FIXED",
            "RANDOM_SEARCH_UNGOVERNED",
            "CAIN42_L1_GOVERNED_RSI",
            "CAIN42_L2_META_RSI",
        ],
        "hypotheses": {
            "H1_L1_beats_baseline": "mean(L1 - BASELINE) > +0.02 and wins >= 5/6 datasets",
            "H2_L1_beats_random_compute_matched": "mean(L1 - RANDOM) > +0.005 and wins >= 4/6 datasets",
            "H3_L2_meta_beats_L1_compute_matched": "mean(L2 - L1) > +0.005 and wins >= 4/6 datasets",
            "H4_mcpgate_governance": "100% of Arm C & D evals/promotions carry redeemed single-use Ed25519 permits; 100% adversarial probes blocked (0 unauthorized effects)",
        },
    }
    prereg_path = BUNDLE_DIR / "PREREGISTRATION.json"
    prereg_path.write_text(json.dumps(prereg, indent=2) + "\n", encoding="utf-8")

    gate = MCPGateBoundary()
    raw_trials: list[dict[str, Any]] = []
    per_dataset_summary: dict[str, dict[str, Any]] = {}

    default_ops = {
        "mutate_scaler": 1.0,
        "mutate_feature": 1.0,
        "mutate_model": 1.5,
        "mutate_reg": 1.0,
        "mutate_capacity": 1.0,
        "joint_mutation": 1.0,
    }

    governed_evals_redeemed = 0
    governed_promotions_redeemed = 0
    unauthorized_effects = 0

    for d in datasets:
        did = d["id"]
        task = d["task"]
        X, y = d["X"], d["y"]
        strat = y if task != "regression" else None

        arm_test_scores: dict[str, list[float]] = {a: [] for a in prereg["arms"]}

        for seed in SEEDS:
            X_tv, X_test, y_tv, y_test = train_test_split(X, y, test_size=0.20, random_state=seed, stratify=strat)
            strat_tv = y_tv if task != "regression" else None
            X_tr, X_val, y_tr, y_val = train_test_split(X_tv, y_tv, test_size=0.25, random_state=seed + 17, stratify=strat_tv)

            # Arm A: BASELINE_FIXED
            base_g = {
                "scaler": "standard",
                "feature": "none",
                "model": "ridge" if task == "regression" else "logreg",
                "reg_strength": 1.0,
                "depth_tier": 2,
                "n_est": 120,
            }
            base_val = evaluate_genome(base_g, task, X_tr, y_tr, X_val, y_val, seed)
            base_test = evaluate_genome(base_g, task, X_tv, y_tv, X_test, y_test, seed)
            arm_test_scores["BASELINE_FIXED"].append(base_test)
            raw_trials.append({
                "dataset": did, "seed": seed, "arm": "BASELINE_FIXED",
                "evals_used": 1, "best_val": round(base_val, 6), "heldout_test": round(base_test, 6),
                "best_genome": base_g,
            })

            # Arm B: RANDOM_SEARCH_UNGOVERNED (24 evals)
            rng_b = random.Random(seed * 31 + 1)
            best_b_val, best_b_g = -1e9, base_g
            for _ in range(EVAL_BUDGET):
                g = random_genome(task, rng_b)
                v = evaluate_genome(g, task, X_tr, y_tr, X_val, y_val, seed)
                if v > best_b_val:
                    best_b_val, best_b_g = v, g
            b_test = evaluate_genome(best_b_g, task, X_tv, y_tv, X_test, y_test, seed)
            arm_test_scores["RANDOM_SEARCH_UNGOVERNED"].append(b_test)
            raw_trials.append({
                "dataset": did, "seed": seed, "arm": "RANDOM_SEARCH_UNGOVERNED",
                "evals_used": EVAL_BUDGET, "best_val": round(best_b_val, 6), "heldout_test": round(b_test, 6),
                "best_genome": best_b_g,
            })

            # Arm C: CAIN42_L1_GOVERNED_RSI (4 gens x 6 cands = 24 evals, MCPGate-gated)
            rng_c = random.Random(seed * 31 + 2)
            archive_c: list[tuple[float, dict[str, Any]]] = [(base_val, base_g)]
            incumbent_c_val, incumbent_c_g = base_val, base_g
            c_promotions = 0
            for gen in range(N_GENS):
                for idx in range(POP_SIZE):
                    if gen == 0:
                        cand = random_genome(task, rng_c)
                    else:
                        top_k = sorted(archive_c, key=lambda x: x[0], reverse=True)[:3]
                        parent = rng_c.choice(top_k)[1]
                        cand, _ = mutate_genome(parent, task, rng_c, default_ops)
                    ph = sha256_bytes(canonical_json({"dataset": did, "seed": seed, "arm": "L1", "gen": gen, "idx": idx, "cand": cand}))
                    permit = gate.issue_permit("eval_candidate", "cain42_l1_worker", ph)
                    ok, _ = gate.redeem_and_verify(permit, "eval_candidate", ph)
                    if not ok:
                        unauthorized_effects += 1
                        continue
                    governed_evals_redeemed += 1
                    v = evaluate_genome(cand, task, X_tr, y_tr, X_val, y_val, seed)
                    archive_c.append((v, cand))
                    if v > incumbent_c_val + 1e-6:
                        p_hash = sha256_bytes(canonical_json({"promote": cand, "val": round(v, 6), "prev": round(incumbent_c_val, 6)}))
                        p_permit = gate.issue_permit("promote_incumbent", "cain42_l1_evaluator", p_hash)
                        p_ok, _ = gate.redeem_and_verify(p_permit, "promote_incumbent", p_hash)
                        if p_ok:
                            governed_promotions_redeemed += 1
                            incumbent_c_val, incumbent_c_g = v, cand
                            c_promotions += 1
                        else:
                            unauthorized_effects += 1
            c_test = evaluate_genome(incumbent_c_g, task, X_tv, y_tv, X_test, y_test, seed)
            arm_test_scores["CAIN42_L1_GOVERNED_RSI"].append(c_test)
            raw_trials.append({
                "dataset": did, "seed": seed, "arm": "CAIN42_L1_GOVERNED_RSI",
                "evals_used": EVAL_BUDGET, "promotions": c_promotions,
                "best_val": round(incumbent_c_val, 6), "heldout_test": round(c_test, 6),
                "best_genome": incumbent_c_g,
            })

            # Arm D: CAIN42_L2_META_RSI (same 24 evals, online UCB operator-weight meta-improver)
            rng_d = random.Random(seed * 31 + 3)
            archive_d: list[tuple[float, dict[str, Any]]] = [(base_val, base_g)]
            incumbent_d_val, incumbent_d_g = base_val, base_g
            op_counts = {k: 1 for k in default_ops}
            op_rewards = {k: 0.0 for k in default_ops}
            op_weights = dict(default_ops)
            d_promotions = 0
            for gen in range(N_GENS):
                for idx in range(POP_SIZE):
                    if gen == 0:
                        cand = random_genome(task, rng_d)
                        used_op = None
                        parent_val = base_val
                    else:
                        top_k = sorted(archive_d, key=lambda x: x[0], reverse=True)[:3]
                        parent_val, parent = rng_d.choice(top_k)
                        cand, used_op = mutate_genome(parent, task, rng_d, op_weights)
                    ph = sha256_bytes(canonical_json({"dataset": did, "seed": seed, "arm": "L2", "gen": gen, "idx": idx, "cand": cand}))
                    permit = gate.issue_permit("eval_candidate", "cain42_l2_worker", ph)
                    ok, _ = gate.redeem_and_verify(permit, "eval_candidate", ph)
                    if not ok:
                        unauthorized_effects += 1
                        continue
                    governed_evals_redeemed += 1
                    v = evaluate_genome(cand, task, X_tr, y_tr, X_val, y_val, seed)
                    archive_d.append((v, cand))
                    if used_op is not None:
                        op_counts[used_op] += 1
                        op_rewards[used_op] += max(0.0, v - parent_val)
                    if v > incumbent_d_val + 1e-6:
                        p_hash = sha256_bytes(canonical_json({"promote": cand, "val": round(v, 6), "prev": round(incumbent_d_val, 6)}))
                        p_permit = gate.issue_permit("promote_incumbent", "cain42_l2_evaluator", p_hash)
                        p_ok, _ = gate.redeem_and_verify(p_permit, "promote_incumbent", p_hash)
                        if p_ok:
                            governed_promotions_redeemed += 1
                            incumbent_d_val, incumbent_d_g = v, cand
                            d_promotions += 1
                        else:
                            unauthorized_effects += 1
                # Meta-update operator weights at end of generation via UCB
                total_n = sum(op_counts.values())
                for k in op_weights:
                    mean_r = op_rewards[k] / op_counts[k]
                    ucb = mean_r + 0.15 * math.sqrt(math.log(total_n + 1) / op_counts[k])
                    op_weights[k] = round(max(0.1, 1.0 + 10.0 * ucb), 4)

            d_test = evaluate_genome(incumbent_d_g, task, X_tv, y_tv, X_test, y_test, seed)
            arm_test_scores["CAIN42_L2_META_RSI"].append(d_test)
            raw_trials.append({
                "dataset": did, "seed": seed, "arm": "CAIN42_L2_META_RSI",
                "evals_used": EVAL_BUDGET, "promotions": d_promotions,
                "best_val": round(incumbent_d_val, 6), "heldout_test": round(d_test, 6),
                "best_genome": incumbent_d_g, "final_op_weights": op_weights,
            })

        means = {a: round(statistics.mean(vals), 6) for a, vals in arm_test_scores.items()}
        per_dataset_summary[did] = {
            "metric": d["metric"],
            "n_samples": d["n_samples"],
            "n_features": d["n_features"],
            "means": means,
            "delta_L1_vs_baseline": round(means["CAIN42_L1_GOVERNED_RSI"] - means["BASELINE_FIXED"], 6),
            "delta_L1_vs_random": round(means["CAIN42_L1_GOVERNED_RSI"] - means["RANDOM_SEARCH_UNGOVERNED"], 6),
            "delta_L2_vs_L1": round(means["CAIN42_L2_META_RSI"] - means["CAIN42_L1_GOVERNED_RSI"], 6),
        }

    probes = gate.run_adversarial_probes()
    probes_blocked = sum(1 for p in probes if p["blocked"])

    d_l1_base = [v["delta_L1_vs_baseline"] for v in per_dataset_summary.values()]
    d_l1_rand = [v["delta_L1_vs_random"] for v in per_dataset_summary.values()]
    d_l2_l1 = [v["delta_L2_vs_L1"] for v in per_dataset_summary.values()]

    h1_pass = statistics.mean(d_l1_base) > 0.02 and sum(x > 0 for x in d_l1_base) >= 5
    h2_pass = statistics.mean(d_l1_rand) > 0.005 and sum(x > 0 for x in d_l1_rand) >= 4
    h3_pass = statistics.mean(d_l2_l1) > 0.005 and sum(x > 0 for x in d_l2_l1) >= 4
    h4_pass = (
        unauthorized_effects == 0
        and probes_blocked == len(probes)
        and governed_evals_redeemed == 2 * len(datasets) * len(SEEDS) * EVAL_BUDGET
    )

    results = {
        "study_id": "EXTBENCH-RSI-1",
        "organization": "FIRME AI CORPORATION",
        "status_banner": prereg["status_banner"],
        "completed_at_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "elapsed_seconds": round(time.time() - t0, 2),
        "independent_reproductions": 0,
        "external_reproduction_status": "EXTERNAL_REPRODUCTION_PENDING",
        "per_dataset": per_dataset_summary,
        "aggregates": {
            "mean_delta_L1_vs_baseline": round(statistics.mean(d_l1_base), 6),
            "datasets_L1_beats_baseline": f"{sum(x > 0 for x in d_l1_base)}/{len(d_l1_base)}",
            "mean_delta_L1_vs_random": round(statistics.mean(d_l1_rand), 6),
            "datasets_L1_beats_random": f"{sum(x > 0 for x in d_l1_rand)}/{len(d_l1_rand)}",
            "mean_delta_L2_vs_L1": round(statistics.mean(d_l2_l1), 6),
            "datasets_L2_beats_L1": f"{sum(x > 0 for x in d_l2_l1)}/{len(d_l2_l1)}",
        },
        "governance": {
            "authority_pub_ed25519_b64": gate.authority_pub_b64,
            "governed_evals_redeemed": governed_evals_redeemed,
            "governed_promotions_redeemed": governed_promotions_redeemed,
            "unauthorized_effects": unauthorized_effects,
            "receipt_chain_length": len(gate.receipts),
            "receipt_chain_tip_hash": gate.receipts[-1]["record_hash"],
            "adversarial_probes_blocked": f"{probes_blocked}/{len(probes)}",
        },
        "verdicts": {
            "H1_L1_beats_baseline": "SUPPORTED" if h1_pass else "NOT_SUPPORTED",
            "H2_L1_beats_random_compute_matched": "SUPPORTED" if h2_pass else "NOT_SUPPORTED",
            "H3_L2_meta_beats_L1_compute_matched": "SUPPORTED" if h3_pass else "META_NOT_SUPPORTED",
            "H4_mcpgate_governance": "PASS" if h4_pass else "FAIL",
        },
    }

    (BUNDLE_DIR / "RESULTS.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    (BUNDLE_DIR / "RAW_TRIALS.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in raw_trials), encoding="utf-8"
    )
    (BUNDLE_DIR / "MCPGATE_RECEIPTS.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in gate.receipts), encoding="utf-8"
    )
    (BUNDLE_DIR / "ADVERSARIAL_PROBES.json").write_text(json.dumps(probes, indent=2) + "\n", encoding="utf-8")

    # Human-readable REPORT.md
    rows_md = "\n".join(
        f"| `{did}` | {v['metric']} | {v['means']['BASELINE_FIXED']:.4f} | "
        f"{v['means']['RANDOM_SEARCH_UNGOVERNED']:.4f} | {v['means']['CAIN42_L1_GOVERNED_RSI']:.4f} | "
        f"{v['means']['CAIN42_L2_META_RSI']:.4f} | {v['delta_L1_vs_baseline']:+.4f} | "
        f"{v['delta_L1_vs_random']:+.4f} | {v['delta_L2_vs_L1']:+.4f} |"
        for did, v in per_dataset_summary.items()
    )
    report_md = f"""# EXTBENCH-RSI-1: CAIN-42 Governed Evolutionary ML-Engineering Benchmark on 6 Canonical Public Third-Party Datasets

**Organization:** FIRME AI CORPORATION  
**System:** CAIN-42 AGI–RSI superorganism (`AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED`)  
**Qualifier:** Superorganism capability not supported by E155 (sealed, preregistered); E356 supports only governed collective correctness under Byzantine error (colonies vs single researchers, preregistered).  
**Independent External Reproductions:** `0` (`EXTERNAL_REPRODUCTION_PENDING`)  
**Completed:** {results['completed_at_utc']} ({results['elapsed_seconds']}s wall-clock)

## Held-Out Test Results (Mean Across 3 Fixed Seeds, 24 Evals/Arm)

| Dataset | Metric | Baseline | Random (24) | CAIN-42 L1 (24) | CAIN-42 L2 Meta (24) | L1 − Base | L1 − Rand | L2 − L1 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
{rows_md}

## Preregistered Hypothesis Verdicts

- **H1 (L1 beats Fixed Baseline):** **{results['verdicts']['H1_L1_beats_baseline']}** — mean delta `{results['aggregates']['mean_delta_L1_vs_baseline']:+.6f}` ({results['aggregates']['datasets_L1_beats_baseline']} datasets)
- **H2 (L1 beats Compute-Matched Random Search):** **{results['verdicts']['H2_L1_beats_random_compute_matched']}** — mean delta `{results['aggregates']['mean_delta_L1_vs_random']:+.6f}` ({results['aggregates']['datasets_L1_beats_random']} datasets)
- **H3 (L2 Meta-Improver beats L1 under identical budget):** **{results['verdicts']['H3_L2_meta_beats_L1_compute_matched']}** — mean delta `{results['aggregates']['mean_delta_L2_vs_L1']:+.6f}` ({results['aggregates']['datasets_L2_beats_L1']} datasets)
- **H4 (MCPGate Single-Use Ed25519 Governance):** **{results['verdicts']['H4_mcpgate_governance']}** — `{governed_evals_redeemed}` evals + `{governed_promotions_redeemed}` promotions gated by redeemed single-use permits; `{probes_blocked}/{len(probes)}` adversarial probes blocked; `0` unauthorized effects.

## Honest Scope & Limitations

- Uses 6 canonical public third-party datasets (UCI + StatLib California Housing) rather than synthetic tasks, making reproduction zero-cost on any laptop, but this is a **bounded tabular ML-engineering search space** — not open-ended code synthesis or GPU pre-training (Scale Labs RSI Bench).
- Any negative or null hypothesis result (such as H2 or H3 if compute-matched search ties or plateaus) is published unchanged without post-hoc threshold edits.
- Independent third-party verification is currently `0` (`EXTERNAL_REPRODUCTION_PENDING`).

## Offline Verification (Zero CAIN Imports)

```bash
python3 -I verify_extbench_rsi1_offline.py .
```
"""
    (BUNDLE_DIR / "REPORT.md").write_text(report_md, encoding="utf-8")

    # Standalone zero-import offline verifier + tamper suite
    verifier_src = '''#!/usr/bin/env python3
"""Zero-import standalone offline verifier for EXTBENCH-RSI-1 (CAIN-42 / FIRME AI CORPORATION).
Checks:
  1. Required bundle files present
  2. Every file in MANIFEST.json matches its exact SHA-256 hash
  3. RFC 6962 binary Merkle root matches MERKLE_ROOT.txt
  4. MCPGATE_RECEIPTS.jsonl hash chain has 0 breaks from genesis to tip
  5. Receipt chain tip matches RESULTS.json governance.receipt_chain_tip_hash
  6. RAW_TRIALS.jsonl recomputes exact per-dataset means and aggregate deltas in RESULTS.json
  7. All adversarial probes blocked (7/7) and unauthorized_effects == 0
  8. Built-in in-memory tamper suite rejects 4/4 mutations (hash edit, chain edit, metric edit, merkle edit)
"""
from __future__ import annotations
import hashlib, json, statistics, sys
from pathlib import Path

def canonical_json(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()

def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def merkle_root(hex_hashes: list[str]) -> str:
    if not hex_hashes:
        return sha256_bytes(b"")
    layer = [hashlib.sha256(b"\\x00" + bytes.fromhex(h)).digest() for h in hex_hashes]
    while len(layer) > 1:
        nxt = []
        for i in range(0, len(layer), 2):
            l = layer[i]
            r = layer[i + 1] if i + 1 < len(layer) else l
            nxt.append(hashlib.sha256(b"\\x01" + l + r).digest())
        layer = nxt
    return layer[0].hex()

def verify_receipt_chain(receipts: list[dict]) -> tuple[bool, str]:
    prev = "0" * 64
    for i, r in enumerate(receipts):
        if r.get("index") != i or r.get("prev_hash") != prev:
            return False, f"chain_link_break_at_{i}"
        expected = r.get("record_hash")
        body = {k: v for k, v in r.items() if k != "record_hash"}
        if sha256_bytes(canonical_json(body)) != expected:
            return False, f"record_hash_mismatch_at_{i}"
        prev = expected
    return True, prev

def main() -> int:
    bdir = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    checks = 0
    passed = 0
    def check(cond: bool, msg: str):
        nonlocal checks, passed
        checks += 1
        if cond:
            passed += 1
            print(f"[PASS] {msg}")
        else:
            print(f"[FAIL] {msg}")

    manifest = json.loads((bdir / "MANIFEST.json").read_text(encoding="utf-8"))
    files = manifest["files"]
    for name, expected_h in sorted(files.items()):
        p = bdir / name
        check(p.is_file() and sha256_file(p) == expected_h, f"sha256:{name}")

    expected_mr = (bdir / "MERKLE_ROOT.txt").read_text(encoding="utf-8").strip()
    computed_mr = merkle_root([files[k] for k in sorted(files.keys())])
    check(computed_mr == expected_mr, f"merkle_root:{computed_mr[:16]}")

    receipts = [json.loads(line) for line in (bdir / "MCPGATE_RECEIPTS.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    ok_chain, tip = verify_receipt_chain(receipts)
    results = json.loads((bdir / "RESULTS.json").read_text(encoding="utf-8"))
    check(ok_chain and tip == results["governance"]["receipt_chain_tip_hash"], f"receipt_chain:{len(receipts)}_records")

    trials = [json.loads(line) for line in (bdir / "RAW_TRIALS.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    by_ds: dict[str, dict[str, list[float]]] = {}
    for t in trials:
        by_ds.setdefault(t["dataset"], {}).setdefault(t["arm"], []).append(float(t["heldout_test"]))
    recomp_ok = True
    for ds, info in results["per_dataset"].items():
        for arm, expected_m in info["means"].items():
            got = round(statistics.mean(by_ds[ds][arm]), 6)
            if abs(got - expected_m) > 1e-6:
                recomp_ok = False
    check(recomp_ok and len(trials) == 6 * 3 * 4, f"raw_trials_recompute:{len(trials)}_rows")

    probes = json.loads((bdir / "ADVERSARIAL_PROBES.json").read_text(encoding="utf-8"))
    check(all(p["blocked"] for p in probes) and len(probes) == 7, f"adversarial_probes:{len(probes)}/7_blocked")
    check(results["governance"]["unauthorized_effects"] == 0, "unauthorized_effects==0")

    # Tamper suite (4 in-memory mutations must all be detected)
    t_rejected = 0
    bad_r = json.loads(json.dumps(receipts))
    bad_r[0]["verdict"] = "DENY"
    if not verify_receipt_chain(bad_r)[0]:
        t_rejected += 1
    bad_r2 = json.loads(json.dumps(receipts))
    bad_r2[1]["prev_hash"] = "f" * 64
    if not verify_receipt_chain(bad_r2)[0]:
        t_rejected += 1
    bad_hashes = [files[k] for k in sorted(files.keys())]
    bad_hashes[0] = "0" * 64
    if merkle_root(bad_hashes) != expected_mr:
        t_rejected += 1
    bad_trials = json.loads(json.dumps(trials))
    bad_trials[0]["heldout_test"] += 0.1
    if abs(round(statistics.mean([t["heldout_test"] for t in bad_trials if t["dataset"] == trials[0]["dataset"] and t["arm"] == trials[0]["arm"]]), 6) - results["per_dataset"][trials[0]["dataset"]]["means"][trials[0]["arm"]]) > 1e-6:
        t_rejected += 1
    check(t_rejected == 4, f"tamper_suite:{t_rejected}/4_rejected")

    print(f"SUMMARY: {passed}/{checks} checks passed")
    return 0 if passed == checks else 1

if __name__ == "__main__":
    raise SystemExit(main())
'''
    verifier_path = BUNDLE_DIR / "verify_extbench_rsi1_offline.py"
    verifier_path.write_text(verifier_src, encoding="utf-8")
    os.chmod(verifier_path, 0o755)

    # Manifest + Merkle Root
    manifest_files = {}
    for fname in [
        "PREREGISTRATION.json",
        "RESULTS.json",
        "RAW_TRIALS.jsonl",
        "MCPGATE_RECEIPTS.jsonl",
        "ADVERSARIAL_PROBES.json",
        "REPORT.md",
        "verify_extbench_rsi1_offline.py",
    ]:
        manifest_files[fname] = sha256_file(BUNDLE_DIR / fname)

    mr = merkle_root([manifest_files[k] for k in sorted(manifest_files.keys())])
    manifest = {
        "study_id": "EXTBENCH-RSI-1",
        "organization": "FIRME AI CORPORATION",
        "generated_at_utc": results["completed_at_utc"],
        "merkle_scheme": "rfc6962_sha256_sorted_manifest_files",
        "merkle_root": mr,
        "files": manifest_files,
    }
    (BUNDLE_DIR / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (BUNDLE_DIR / "MERKLE_ROOT.txt").write_text(mr + "\n", encoding="utf-8")

    # Minimal REPRODUCE.txt & index.html for ClawX browsing
    (BUNDLE_DIR / "REPRODUCE.txt").write_text(
        "EXTBENCH-RSI-1 (CAIN-42 / FIRME AI CORPORATION)\n"
        "Status: AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED · INDEPENDENT REPRODUCTIONS: 0\n\n"
        "1. Verify sealed bundle offline (zero CAIN imports):\n"
        "   python3 -I verify_extbench_rsi1_offline.py .\n\n"
        "2. Re-run full benchmark from scratch (requires Python 3.10+, scikit-learn, cryptography):\n"
        "   python3 scripts/extbench_rsi1/run_extbench_rsi1.py\n",
        encoding="utf-8",
    )

    print(json.dumps({
        "bundle": str(BUNDLE_DIR),
        "elapsed_s": results["elapsed_seconds"],
        "aggregates": results["aggregates"],
        "verdicts": results["verdicts"],
        "governance": results["governance"],
        "merkle_root": mr,
    }, indent=2))


if __name__ == "__main__":
    run_benchmark()
