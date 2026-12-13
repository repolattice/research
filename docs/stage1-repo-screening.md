# Stage 1: Large-Scale GitHub 30-Day Churn Scan, Codebase Scale Audit & `gemini-4-neon-medium` Memory-Drift Audit

Completed on **2026-12-12** across **574** high-star open-source GitHub repositories (`~/data/4-repolattice/stage1_scan/`) followed by deep self-reflection audits and strict LoC scale profiling on **20** shortlisted frameworks (`~/data/4-repolattice/stage1_audits/`).

## 1. Stage 1a — 574-Repository Quantitative 30-Day Structural Churn Funnel

- **Method:** Queried GitHub Search API across star tiers (`3k..150k+`) and domains (`Python`, `Rust`, `TypeScript`), cloned blobless 30-day commit trees (`--filter=blob:none --shallow-since=2026-11-08`), and analyzed strictly single-parent commits (`--min-parents=1 --max-parents=1 --raw` since `2026-11-12T00:00:00Z` to eliminate shallow-graft boundary artifacts).
- **Filter Results:**
  - `574` deduplicated well-known repositories discovered;
  - `423` valid large codebases with $\ge 50$ core source files, $\ge 4$ core module directories, and $\ge 10$ test files;
  - **`214` framework-stable repositories eliminated** (e.g., `microsoft/autogen` score `0.0`, `camel-ai/camel` `2.7`, `run-llama/llama_index` `10.1`, `stanfordnlp/dspy` `13.3`, `pydantic/pydantic` `15.3`);
  - **`209` high-churn survivors** exhibiting heavy multi-directory commits, core file turnover, and active refactoring in the last 30 days.

## 2. Stage 1b & Scale Filter — Why Repository Scale Matters

Partial-reading hallucinations ("blind men and an elephant") only manifest structurally when a repository is **too massive to brute-force via `ripgrep`** (thousands of production source files, ~1M to 5.7M lines of code). An exact LoC audit across all audited candidates (excluding `docs/`, `examples/`, `.venv/`, `node_modules/`, and separating production code from test code) revealed a sharp divide between medium-sized packages (`144k`–`328k` prod LoC, `388`–`878` prod files, which were eliminated from the main benchmark) and **million-plus-LoC mega-repositories**:

| Rank | Repository | Head SHA | Total Code LoC | Prod LoC (`Files`) | Test LoC (`Files`) | Memory Drift | Intra-Repo Traps | CPU Testability | HPI | Stage 2 Selection |
| --- | --- | --- | ---: | ---: | ---: | :---: | :---: | :---: | :---: | --- |
| 1 | `huggingface/transformers` | `bfd7eeb` | **1,915,512** | `1,411,833` (`3,449`) | `503,679` (`1,226`) | `9/10` | `8/10` | `8/10` | **`6.93`** | **Selected (Mega)** |
| 2 | `pydantic/pydantic-ai` | `ef4aecd` | **1,700,549** | `523,035` (`1,552`) | `1,177,514` (`1,706`) | `9/10` | `9/10` | `9/10` | **`6.84`** | **Selected (Mega)** |
| 3 | `BerriAI/litellm` | `b126e5fb` | **5,691,905** | `2,113,542` (`7,393`) | `3,578,363` (`7,957`) | `9/10` | `9/10` | `8/10` | **`6.48`** | **Selected (Mega, Py+Rust)** |
| 4 | `sgl-project/sglang` | `244c62ee` | **4,051,482** | `2,647,922` (`6,375`) | `1,403,560` (`4,897`) | `9/10` | `8/10` | `8/10` | **`6.16`** | **Selected (Mega)** |
| 5 | `marimo-team/marimo` | `e692ed8` | **968,168** | `476,759` (`2,824`) | `491,409` (`1,581`) | `8/10` | `8/10` | `9/10` | **`6.08`** | **Selected (Mega)** |
| 6 | `PrefectHQ/prefect` | `d205e38` | **971,462** | `470,048` (`2,400`) | `501,414` (`1,325`) | `7/10` | `9/10` | `8/10` | **`5.69`** | **Selected (Mega)** |
| 7 | `vllm-project/vllm` | `5f121cf` | **3,132,232** | `2,006,665` (`5,005`) | `1,125,567` (`2,869`) | `8/10` | `8/10` | `6/10` | **`5.12`** | **Selected (Mega)** |
| — | `HKUDS/LightRAG` | `40a1c074` | `559,012` | `233,104` (`388`) | `325,908` (`112`) | `9/10` | `9/10` | `9/10` | `5.99` | Excluded (<1,000 prod files) |
| — | `PrefectHQ/fastmcp` | `ee09c36` | `393,218` | `144,210` (`503`) | `249,008` (`428`) | `9/10` | `8/10` | `9/10` | `5.69` | Excluded (<1,000 prod files) |
| — | `gptme/gptme` | `89876a2` | `818,940` | `327,815` (`833`) | `491,125` (`311`) | `9/10` | `8/10` | `9/10` | `5.69` | Excluded (<1,000 prod files) |
| — | `OpenHands/software-agent-sdk` | `23a8915` | `601,744` | `268,190` (`878`) | `333,554` (`612`) | `8/10` | `8/10` | `9/10` | `5.32` | Excluded (<1,000 prod files) |
| — | `astral-sh/ruff` | `91da9ce` | Rust `56` crates | `2,998` Rust files | `2,514` test files | `7/10` | `6/10` | `1/10` (`pytest`) | `2.88` | Excluded (no `pytest` suite) |

## 3. Selected Mega-Repository Corpus Summary

The **7 selected mega-repositories** span **18,431,310 total lines of code** (`9,649,804` lines of production code across **`28,998` production source files** and `8,781,506` lines of test code across `21,561` test files). Every single one has a verified pure-CPU `.venv/bin/pytest` environment on `repolattice-exp` (`10.128.0.3:/exp/repos/`), including compiled PyO3 Rust crates (`90+` crates via `maturin`) for `BerriAI/litellm`.
