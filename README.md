# RepoLattice Research Artifacts & Paper

Companion research repository for **[RepoLattice](https://github.com/repolattice/repolattice)** (`pip install repolattice`), containing the compiled academic paper, LaTeX source, publication figures, 18.43M-LoC mega-repository benchmark definitions, experiment harnesses, and complete raw data across **190 controlled end-to-end agent trials**.

> **Software Package & Plugin:** See [`repolattice/repolattice`](https://github.com/repolattice/repolattice) (PyPI: [`repolattice`](https://pypi.org/project/repolattice/)).

---

## Paper

- **Compiled PDF:** [`paper/repolattice-paper.pdf`](paper/repolattice-paper.pdf) — *RepoLattice: Mitigating Repository-Induced Hallucinations in AI Coding Agents via Multi-View Hierarchical Module Documentation* (5 pages, two-column format)
- **Presentation Slides:** [`presentation/repolattice-presentation.pptx`](presentation/repolattice-presentation.pptx) — 10-slide minimalist 2-color academic presentation deck (problem → prior work → method with real Prefect lattice/card example → setup → experiment dependency flowchart & case studies → conclusion; reproducible via `scripts/generate_slide_diagrams_v2.py` & `scripts/build_presentation.py`)
- **LaTeX Source:** [`paper/main.tex`](paper/main.tex), [`paper/references.bib`](paper/references.bib), [`paper/Makefile`](paper/Makefile)
- **Rebuild locally:**
  ```bash
  cd paper && make
  ```

---

## Key Empirical Highlights (190 Controlled Trials across 7 Mega-Repos = 18.43M LoC)

Evaluated with `gemini-4-neon-medium` across `BerriAI/litellm`, `sgl-project/sglang`, `vllm-project/vllm`, `huggingface/transformers`, `pydantic/pydantic-ai`, `PrefectHQ/prefect`, and `marimo-team/marimo`:

| Experiment | Scale & Scope | Headline Result |
| :--- | :--- | :--- |
| **Exp 1: Constraint Spectrum** | 120 paired trials (`M01`–`M20` × 6 conditions) | Single-view trees hit a **Single-Partition Ceiling** (`C2`: 85%, `C1`: 90%, n.s.); multi-view (`C3`) and overlap DAG (`C4`) achieve **100.0% (20/20)** invariant-sound pass (`0` silent flaws; **McNemar $p=0.0312$, Fisher $p=0.0236$**), **100% (`80/80`)** zero-CLI pointer uptake, **$-10.6\%$ output tokens** ($p=0.0328$), **$-17.3\%$ cache-read tokens**, and **50% fewer timeouts** (`C4`: `6 → 3`). |
| **Exp 3 v2: 60-Subsystem Scaling** | 20 trials (`120–155 KB` unbiased alphabetical corpus) | Monolithic `AGENTS.md` hits a **~24 KB harness truncation cliff**, collapsing to **60.0% (6/10)** (`0/4` on bare-failing tasks); `C3_full_scale_v013` stays **100.0% lossless (10/10, Fisher $p=0.0433$)**, runs **21.6 s faster**, and reads strictly $O(K)$ constant context (**3.60/60 = 6.0%** cards). |
| **Exp 4: Bootstrap Economics** | 10 trials on the 5 bare-failing tasks | **0-token pure-Python static analyzer** (`repolattice bootstrap`, `$0.00`, `0` LLM tokens) recovers **60.0% (3/5)** of silent flaws, outperforming shallow `$0.001` DeepSeek LLM summaries (**40.0%, 2/5**). |
| **Exp 2: Evolution & Write-Sync** | 32 runs (`E1`–`E4`, `S1`–`S6`, `P1`–`P4`) | Surgical write-sync touches only **1–2 cards (24.0% mean blast radius vs. 100% monolithic contention)** with `4/4` downstream pass; stale docs impose **+9.7% to +49.9%** contradiction-resolution latency penalties. |

![Experiment 1: RepoLattice Constraint Spectrum](figures/fig1_constraint_spectrum.png)

---

## Repository Structure

```text
.
├── paper/                      # Publication-ready academic paper (LaTeX + BibTeX + compiled PDF)
│   ├── main.tex
│   ├── references.bib
│   ├── Makefile
│   └── repolattice-paper.pdf
├── figures/                    # High-resolution publication figures (fig1..fig4)
├── docs/                       # Markdown research report, presentation outline, Stage 1 & 2 audits
│   ├── report.md
│   ├── presentation-outline.md
│   ├── stage1-repo-screening.md
│   └── stage2-benchmark-audit.md
├── scripts/                    # Reproducible screening, benchmark, evaluation, and plotting scripts
└── data/
    ├── results_summary.json    # Clean machine-readable aggregate of all 190 controlled trials
    └── raw/                    # Per-trial JSON logs, patches, and stage-by-stage artifacts
        ├── stage1_scan/
        ├── stage1_audits/
        ├── stage2_bare_mega/
        ├── stage3_exp1/
        ├── stage3_exp2/
        ├── stage3_exp2_v2/
        ├── stage3_exp2b_poisoning/
        ├── stage3_exp3/
        ├── stage3_exp3_v2/
        └── stage3_exp4_bootstrap/
```

## Notes on Environment Variables

Any optional LLM comparison script (such as `scripts/stage3_exp4_bootstrap.py` for the `$0.001` DeepSeek tier) expects `DEEPSEEK_API_KEY` to be provided via environment variable; no API keys or credentials are stored in this repository.
