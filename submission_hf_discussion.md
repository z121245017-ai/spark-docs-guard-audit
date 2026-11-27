# [HER Hack-Astron #8] [Spark × SkillHub] Offline Docs-vs-Code Drift Auditor with Deterministic Grounding Gate

> **Repo & Interactive Replay Source**: `https://github.com/z121245017-ai/spark-docs-guard-audit` *(update URL if fork/mirror differs)*

---

## Project and track
- **Project name**: DocsGuard Drift Auditor (`spark-docs-guard-audit`)
- **Track**: Developer Tools (plus Documents & Extraction verification)

## User and task
- **Who uses the result, and what problem do they face?**
  Solo developers, QA reviewers, and open-source maintainers who change CLI flags, environment variables, HTTP routes, or extension permissions (`manifest.json`) and need a zero-cost local sanity check before release to catch stale `README.md` / `CHANGELOG.md` / API docs—without paying cloud token costs or trusting unverified LLM claims.
- **Sample input and acceptance criteria chosen before the run**:
  8 self-contained `[DOC]` vs `[SOURCE]` pairs (`cases.json`: 5 intentional `DRIFT` cases across CLI flags, env defaults, HTTP endpoints, function signatures, and extension permissions; 3 `CLEAN` cases across config loader, CLI packager stub, and Express error handlers).
  Acceptance criteria fixed prior to running:
  1. Valid JSON output matching `{ "verdict": "CLEAN" | "DRIFT", "findings": [...] }` without parser crashes.
  2. Every reported `claim_in_doc` and `reality_in_code` verified against `[DOC]` and `[SOURCE]` (`0` hallucinated symbols/paths).
  3. Honest reporting of false positives, exact substring mismatches, and latency.

## SkillHub skill and Spark-X2.6-4B
- **Skill name, detail page, source and version**:
  `github/docs-guard` (`versionId: 14111`, commit `0.0.0-git.ffa26036b7b5`), installed via `npx --yes @astron-team/skillhub@0.3.1 install 14111`.
- **Agent host and steps guided by the skill**:
  Antigravity agent orchestrated benchmark creation, mapped `docs-guard` rules (`Rule 1` verbatim identifier accuracy, `Rule 3` behavior/defaults, `Rule 5` versioning & permissions) into an auditable JSON schema, diagnosed an initial greedy-regex & unbounded-thinking timeout bug (`0/8` -> `8/8` valid JSON), and built the deterministic verifier + interactive `replay.html`.
- **Model source, revision and step performed by Spark**:
  `Spark-X2.6-4B-Q4_K_M.gguf` (`3.30 GB`, SHA-256 `91cb2811aebb47ac916aa619d27d4cdd7f4143106b7917accb8ead4cd7f5cbd9`) from `XHToken/Spark-X2.6-4B`. Spark performs the core semantic comparison step locally over each `[DOC]` vs `[SOURCE]` pair, emitting structured mismatch findings and rule tags.
- **Other models, tools or services and their roles**:
  - `llama-server` (`llama.cpp 1.1.0`, Apple Metal) serves local inference over loopback HTTP (`127.0.0.1`).
  - Deterministic Python `unittest` (`test_verifier.py`) + zero-dependency standalone Chrome CDP (`render_walkthrough.mjs`) validate schema decoding, substring grounding, and `replay.html` rendering with zero external runtime dependencies.

## Demo (illustrated walkthrough)
1. **Live Interactive Evidence Replay (`replay.html` — `case_01_cli_flag_drift`)**:
   Shows `8/8` valid JSON, `7/8` (`87.5%`) accuracy, `10` verified findings, `0` hallucinations, and Spark catching `--defer-publish` vs `'manual-publish'` (`Rule 1`) directly beside its reasoning trace:
   `https://raw.githubusercontent.com/z121245017-ai/spark-docs-guard-audit/main/assets/overview.png`
2. **Honest Edge-Case Disagreement (`case_06_clean_cli_packager`)**:
   Shows Spark flagging stub `buildZip()` for returning `{ srcDir, outZip, files }` instead of writing an archive (`Rule 3`, `1/1` grounded quote), illustrating why unit stubs still benefit from human review:
   `https://raw.githubusercontent.com/z121245017-ai/spark-docs-guard-audit/main/assets/disagreement_case06.png`
3. **Example Actual Input → Raw Spark Output → Human Review (`case_01`)**:
   - **Input**: `docs/cli-usage.md` documenting `--defer-publish` vs `src/release.mjs` defining `'manual-publish': { type: 'boolean', default: true }`.
   - **Raw Spark Output**: `{"verdict": "DRIFT", "findings": [{"claim_in_doc": "Pass \`--defer-publish\` to generate an upload bundle marked for manual store release.", "reality_in_code": "'manual-publish': { type: 'boolean', default: true },", "rule": "Rule 1"}, {"claim_in_doc": "Run \`node release.mjs --dry-run\` to validate manifest files without writing an archive.", "reality_in_code": "'dry-run': { type: 'boolean', default: false },", "rule": "Rule 3"}]}`
   - **Deterministic Verifier + Review**: Both quotes exist verbatim (`exact=2`, `hall=0`). Human accepts Finding #1 (`Rule 1` CLI flag rename) immediately and treats Finding #2 (`Rule 3` stub lack of implementation detail) as informational.

## Reproduction
- **Installation and run steps**:
  ```bash
  git clone https://github.com/z121245017-ai/spark-docs-guard-audit.git
  cd spark-docs-guard-audit
  npx --yes @astron-team/skillhub@0.3.1 install 14111
  python3 -m unittest -v test_verifier.py
  python3 run_benchmark.py
  python3 build_replay.py
  ```
- **Hardware, runtime version, precision or quantization, prompts and settings**:
  Apple M5 Pro (48 GB unified memory, macOS), `llama-server` (`llama.cpp 1.1.0`), `Spark-X2.6-4B-Q4_K_M.gguf`, `-c 4096 --reasoning-format deepseek --reasoning-budget 1100`, `temperature: 0.0`, `max_tokens: 2048`. Prompt constrains Spark to `github/docs-guard` Rules 1/3/5 and strict JSON output.

## Results and limitations
- **Observed results, evaluation method and sample size**:
  Across `n = 8` de-identified benchmark cases:
  - **8 / 8 (`100%`)** valid structured JSON (improved from `0 / 8` after fixing unbounded thinking exhaustion with `--reasoning-budget 1100` and replacing greedy regex extraction with post-thinking `JSONDecoder().raw_decode`).
  - **7 / 8 (`87.5%`)** exact expected verdict (`5 / 5` `DRIFT` detected; `2 / 3` `CLEAN` confirmed).
  - **10 / 10** findings passed deterministic grounding with **0 hallucinated citations** (`7` exact substring pairs, `3` multi-line JS matches where Spark stripped `1: ` line prefixes).
  - Latency: `15.64s – 25.33s` per audit (`~21.1s` mean).
- **Failures, improvements and points requiring human review**:
  - `case_06_clean_cli_packager` was marked `DRIFT` (`Rule 3`) instead of `CLEAN` because the mock `buildZip` implementation only filters `allowlist` and returns metadata rather than invoking zip I/O. Keeping `--reasoning-budget 1100` fixed 3 earlier timeouts (`case_01`, `case_03`, `case_06`) cleanly, while line-numbered source snippets should either omit line numbers or be stripped prior to exact substring checking.

## Contributors and disclosure
- **Individual entry**: `z121245017-ai` (GitHub: `https://github.com/z121245017-ai`)
- **How AI assisted development**: Antigravity AI assisted with authoring the deterministic harness, `replay.html`, standalone CDP verification scripts, and documentation, while all local benchmark runs, failure debugging, and final verification were executed and verified on-device against real `Spark-X2.6-4B-Q4_K_M.gguf` output.
- **Data and dependency sources and permissions**: All 8 test fixtures in `cases.json` are self-authored de-identified examples; `github/docs-guard` is sourced via SkillHub; all code in the repository is original.

---

## GitHub Issue #32 Registration Comment (Copy-Paste After Publishing HF Discussion)

```markdown
Submitted entry to Hugging Face Community Discussions:
- Discussion link: https://huggingface.co/XHToken/Spark-X2.6-4B/discussions/<REPLACE_WITH_NUMBER>
- Reproducible code & offline evidence viewer: https://github.com/z121245017-ai/spark-docs-guard-audit
- SkillHub skill used: `github/docs-guard` (versionId `14111`, `0.0.0-git.ffa26036b7b5`)
- Local model & runtime: `Spark-X2.6-4B-Q4_K_M.gguf` via `llama-server` (`llama.cpp 1.1.0`, `--reasoning-budget 1100`) — 8/8 valid JSON, 7/8 (87.5%) verdict accuracy, 10/10 grounded findings, 0 hallucinated citations.
- Individual contributor: https://github.com/z121245017-ai
```
