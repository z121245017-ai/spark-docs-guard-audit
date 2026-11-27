# DocsGuard Drift Auditor — Spark-X2.6-4B × SkillHub Benchmark & Replay

> Entry for **HER Hack-Astron #8 | Spark × SkillHub Agent Skills Challenge** (Developer Tools track)

A reproducible, offline-first documentation drift auditor pairing the SkillHub **`github/docs-guard`** skill (`versionId: 14111`) with local **`Spark-X2.6-4B-Q4_K_M.gguf`** (`llama-server`, Apple Silicon Metal) and a deterministic Python substring verifier that rejects hallucinated citations.

## Why This Exists
Maintainers and solo developers frequently update CLI flags, environment variables, HTTP routes, or extension permissions in source code while forgetting to update `README.md`, `CHANGELOG.md`, or API docs. Running cloud frontier models on every local diff is costly, whereas small local 4B models often fabricate symbol names or emit malformed JSON when asked to audit code.

We combine:
1. **SkillHub Skill (`github/docs-guard@0.0.0-git.ffa26036b7b5`)**: Supplies the structured rule taxonomy (`Rule 1` accuracy, `Rule 3` behavior/defaults, `Rule 5` versioning & permissions drift).
2. **Local Inference (`Spark-X2.6-4B-Q4_K_M.gguf` via `llama-server`)**: Executes bounded reasoning (`--reasoning-budget 1100`, `temperature=0.0`) over `[DOC]` vs `[SOURCE]` pairs locally at `$0` API cost.
3. **Deterministic Grounding Gate (`run_benchmark.py` + `test_verifier.py`)**: Extracts the post-thinking JSON payload via `json.JSONDecoder().raw_decode` and verifies every `claim_in_doc` and `reality_in_code` against the actual input text.

## Verified Benchmark Results (`8` Cases)

| Metric | Value | Notes |
|---|---:|---|
| SkillHub Skill | `github/docs-guard` (`versionId: 14111`) | Installed via `@astron-team/skillhub@0.3.1` |
| Model & Quantization | `Spark-X2.6-4B-Q4_K_M.gguf` (`3.30 GB`) | SHA-256: `91cb2811aebb47ac916aa619d27d4cdd7f4143106b7917accb8ead4cd7f5cbd9` |
| Runtime & Hardware | `/opt/homebrew/bin/llama-server` (`llama.cpp 1.1.0`) | Apple M5 Pro (48 GB), `-c 4096 --reasoning-format deepseek --reasoning-budget 1100` |
| Valid JSON Output | **8 / 8 (100%)** | Zero malformed responses after post-thinking decoder |
| Verdict Accuracy | **7 / 8 (87.5%)** | 5/5 DRIFT caught, 2/3 CLEAN passed, 1 over-strict FP (`case_06`) |
| Verified Findings | **10 / 10 (0 hallucinations)** | 7 strict exact substring pairs + 3 token-verified pairs (stripped `N: ` line numbers) |
| Latency / Audit | **15.64s – 25.33s** | Mean ~21.1s on local Metal |

### Honest Failure & Limitation Analysis
- **`case_06_clean_cli_packager` (Over-strict False Positive)**: Ground truth expected `CLEAN` because the doc summarized `buildZip(srcDir, outZip, allowlist)` excluding `node_modules` and `.git`. Spark predicted `DRIFT` (`Rule 3`) quoting `return { srcDir, outZip, files };` because the stub function returns a metadata object instead of copying files on disk. Strictly speaking, Spark's observation is literally true against the stub body (`1/1` exact citation), highlighting why unit stubs require human judgment when evaluating behavior claims.
- **`case_03_http_endpoint_drift` Line-Number Stripping**: Spark extracted exact multi-line JS blocks but removed the `1: `, `2: ` line prefixes present in `[SOURCE]`, yielding `0` literal-char substring pairs while passing token-grounded verification (`0` hallucinations).
- **Single-File Pair Scope**: Each benchmark case checks one `[DOC]` excerpt against one `[SOURCE]` excerpt inside a `4096`-token context window; cross-repository dependency graphs require upstream chunking by the agent host.

## Quick Reproduction

```bash
# 1. Install skill from SkillHub
npx --yes @astron-team/skillhub@0.3.1 install 14111

# 2. Run deterministic unit tests (no model weights required)
python3 -m unittest -v test_verifier.py

# 3. Run live local benchmark against Spark-X2.6-4B-Q4_K_M.gguf (requires llama.cpp)
SPARK_MODEL_PATH=./models/Spark-X2.6-4B-Q4_K_M.gguf python3 run_benchmark.py

# 4. Rebuild offline interactive replay.html & re-verify screenshots via standalone Chrome CDP
python3 build_replay.py
node render_walkthrough.mjs
```

Open [`replay.html`](./replay.html) directly in any browser to inspect all 8 cases side-by-side (`[DOC]`, `[SOURCE]`, Spark JSON output, reasoning excerpt, and grounding counts).

## Screenshots

### Benchmark Overview (`case_01_cli_flag_drift` — Rule 1 & Rule 3 Verified)
![Benchmark Overview](./assets/overview.png)

### Honest Disagreement Inspection (`case_06_clean_cli_packager`)
![Disagreement Case 06](./assets/disagreement_case06.png)
