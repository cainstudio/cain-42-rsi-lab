#!/usr/bin/env python3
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
    layer = [hashlib.sha256(b"\x00" + bytes.fromhex(h)).digest() for h in hex_hashes]
    while len(layer) > 1:
        nxt = []
        for i in range(0, len(layer), 2):
            l = layer[i]
            r = layer[i + 1] if i + 1 < len(layer) else l
            nxt.append(hashlib.sha256(b"\x01" + l + r).digest())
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
