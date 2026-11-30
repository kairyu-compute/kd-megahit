#!/usr/bin/env python3
"""Differential parity and portability test suite for kd-megahit (SamoyedMeta)."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import random
import subprocess
import tempfile
from pathlib import Path


def read_fasta_records(path: Path) -> list[tuple[str, str]]:
    recs: list[tuple[str, str]] = []
    name: str | None = None
    chunks: list[str] = []
    with open(path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            if line.startswith(">"):
                if name is not None:
                    recs.append((name, "".join(chunks).upper()))
                name = line[1:].split()[0]
                chunks = []
            else:
                chunks.append(line)
    if name is not None:
        recs.append((name, "".join(chunks).upper()))
    return recs


def revcomp(seq: str) -> str:
    return seq.translate(str.maketrans("ACGTNacgtn", "TGCANtgcan"))[::-1]


def canonical_contig_set(path: Path) -> list[str]:
    seqs = []
    for _, seq in read_fasta_records(path):
        rc = revcomp(seq)
        seqs.append(seq if seq <= rc else rc)
    seqs.sort()
    return seqs


def make_synthetic_bacterial_genome(length: int = 80_000, seed: int = 77) -> str:
    rng = random.Random(seed)
    bases = "ACGT"
    return "".join(rng.choice(bases) for _ in range(length))


def simulate_paired_reads(
    genome_seq: str,
    r1_path: Path,
    r2_path: Path,
    coverage: int = 30,
    read_len: int = 150,
    insert_len: int = 350,
    seed: int = 303,
) -> int:
    rng = random.Random(seed)
    n = len(genome_seq)
    n_pairs = max(100, int((n * coverage) / (2 * read_len)))
    qual = "I" * read_len
    bases = "ACGT"
    with gzip.open(r1_path, "wt", encoding="utf-8") as f1, gzip.open(r2_path, "wt", encoding="utf-8") as f2:
        for i in range(n_pairs):
            start = rng.randint(0, n - insert_len - 1)
            frag = genome_seq[start : start + insert_len]
            s1 = list(frag[:read_len])
            s2 = list(revcomp(frag[-read_len:]))
            # 0.2% substitution error
            if rng.random() < 0.25:
                p = rng.randint(0, read_len - 1)
                s1[p] = bases[(bases.index(s1[p]) + 1) % 4] if s1[p] in bases else "A"
            if rng.random() < 0.25:
                p = rng.randint(0, read_len - 1)
                s2[p] = bases[(bases.index(s2[p]) + 1) % 4] if s2[p] in bases else "C"
            f1.write(f"@pair_{i}/1\n{''.join(s1)}\n+\n{qual}\n")
            f2.write(f"@pair_{i}/2\n{''.join(s2)}\n+\n{qual}\n")
    return n_pairs


def run_cmd(cmd: list[str]) -> subprocess.CompletedProcess:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(
            f"Command failed ({proc.returncode}): {' '.join(cmd)}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc


def main() -> int:
    parser = argparse.ArgumentParser(description="Parity and portability test for kd-megahit.")
    parser.add_argument("--dist-dir", type=Path, required=True, help="Directory containing kd-megahit & megahit")
    parser.add_argument("--stock-megahit", type=Path, default=None, help="Optional unmodified stock megahit script")
    parser.add_argument("--genome", type=Path, default=None, help="Optional bacterial FASTA (e.g. prok_genome_500kb.fa)")
    parser.add_argument("--max-bp", type=int, default=120_000, help="Subsequence length to assemble quickly [120000]")
    parser.add_argument("--json-out", type=Path, default=None)
    args = parser.parse_args()

    kd_bin = args.dist_dir / "kd-megahit"
    if not kd_bin.exists():
        raise FileNotFoundError(f"Missing kd-megahit binary: {kd_bin}")

    # 1. Verify --doctor and --version
    doc_proc = run_cmd([str(kd_bin), "--doctor-json"])
    doc = json.loads(doc_proc.stdout)
    assert doc["all_binaries_ok"] is True, f"--doctor failed: {doc}"
    ver_proc = run_cmd([str(kd_bin), "--version"])
    assert "kd-megahit" in ver_proc.stdout

    with tempfile.TemporaryDirectory(prefix="kd_megahit_parity_") as tmp:
        work = Path(tmp)

        # 2. Verify built-in upstream --test passes cleanly (note: --test cleans up its output dir on pass)
        test_out = work / "builtin_test"
        test_proc = run_cmd([str(kd_bin), "--test", "-t", "2", "-o", str(test_out)])
        assert "ALL DONE" in test_proc.stderr or "ALL DONE" in test_proc.stdout

        # 3. Prepare paired short-read bacterial fixture
        if args.genome and args.genome.exists():
            recs = read_fasta_records(args.genome)
            genome_seq = recs[0][1][: args.max_bp]
            genome_label = f"{args.genome.name}[:{len(genome_seq)}bp]"
        else:
            genome_seq = make_synthetic_bacterial_genome(length=min(80_000, args.max_bp))
            genome_label = f"synthetic_{len(genome_seq)}bp"

        r1 = work / "reads_R1.fastq.gz"
        r2 = work / "reads_R2.fastq.gz"
        n_pairs = simulate_paired_reads(genome_seq, r1, r2, coverage=30)

        # Deterministic 1-thread run with explicit -m 536870912
        kd_out_1t = work / "kd_1t"
        run_cmd(
            [
                str(kd_bin),
                "-1",
                str(r1),
                "-2",
                str(r2),
                "-t",
                "1",
                "-m",
                "536870912",
                "--k-list",
                "21,41,61,81",
                "-o",
                str(kd_out_1t),
            ]
        )
        kd_contigs = canonical_contig_set(kd_out_1t / "final.contigs.fa")
        kd_total_bp = sum(len(s) for s in kd_contigs)
        assert len(kd_contigs) >= 1 and kd_total_bp >= int(len(genome_seq) * 0.98), (
            f"Assembly unexpectedly short: {len(kd_contigs)} contigs, {kd_total_bp} bp vs {len(genome_seq)} bp"
        )

        # Advisory --memory-budget 1G (deterministic -t 1)
        kd_out_budget = work / "kd_budget"
        b_proc = run_cmd(
            [
                str(kd_bin),
                "--memory-budget",
                "1G",
                "-1",
                str(r1),
                "-2",
                str(r2),
                "-t",
                "1",
                "--k-list",
                "21,41,61,81",
                "-o",
                str(kd_out_budget),
            ]
        )
        assert "[kd-megahit] advisory budget=" in b_proc.stderr
        budget_contigs = canonical_contig_set(kd_out_budget / "final.contigs.fa")
        assert budget_contigs == kd_contigs, "--memory-budget 1G contigs differed from -m 536870912"

        # Multi-threaded -t 4 stress check (verifies LLVM libomp Lv2Sort slot fix on macOS/Linux)
        kd_out_4t = work / "kd_4t"
        run_cmd(
            [
                str(kd_bin),
                "--memory-budget",
                "1G",
                "-1",
                str(r1),
                "-2",
                str(r2),
                "-t",
                "4",
                "--k-list",
                "21,41,61,81",
                "-o",
                str(kd_out_4t),
            ]
        )
        mt_contigs = canonical_contig_set(kd_out_4t / "final.contigs.fa")
        assert len(mt_contigs) >= 1 and sum(len(s) for s in mt_contigs) >= int(len(genome_seq) * 0.98)

        stock_compared = False
        stock_exact_contig_diffs = 0
        if args.stock_megahit is not None and args.stock_megahit.exists():
            stock_compared = True
            stock_out = work / "stock_1t"
            run_cmd(
                [
                    "python3",
                    str(args.stock_megahit),
                    "-1",
                    str(r1),
                    "-2",
                    str(r2),
                    "-t",
                    "1",
                    "-m",
                    "536870912",
                    "--k-list",
                    "21,41,61,81",
                    "-o",
                    str(stock_out),
                ]
            )
            stock_contigs = canonical_contig_set(stock_out / "final.contigs.fa")
            if stock_contigs != kd_contigs:
                stock_exact_contig_diffs = abs(len(stock_contigs) - len(kd_contigs)) + sum(
                    1 for a, b in zip(stock_contigs, kd_contigs) if a != b
                )
            assert stock_exact_contig_diffs == 0, f"Contig parity diff vs stock megahit: {stock_exact_contig_diffs}"

        contig_sha256 = hashlib.sha256("\n".join(kd_contigs).encode()).hexdigest()
        summary = {
            "status": "PASS",
            "fixture": genome_label,
            "genome_bp": len(genome_seq),
            "read_pairs": n_pairs,
            "num_contigs": len(kd_contigs),
            "assembled_bp": kd_total_bp,
            "longest_contig_bp": max(len(s) for s in kd_contigs),
            "canonical_contigs_sha256": contig_sha256,
            "memory_budget_1G_exact_match": True,
            "builtin_test_passed": True,
            "stock_compared": stock_compared,
            "stock_exact_contig_diffs": stock_exact_contig_diffs,
            "doctor": doc,
        }
        print(json.dumps(summary, indent=2))
        if args.json_out:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
