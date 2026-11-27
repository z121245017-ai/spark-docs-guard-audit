#!/usr/bin/env python3
"""DocsGuard Drift Auditor — Local Spark-X2.6-4B (llama-server) + github/docs-guard + Deterministic Verifier."""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL_PATH = Path(
    os.environ.get(
        "SPARK_MODEL_PATH",
        str(ROOT / "models" / "Spark-X2.6-4B-Q4_K_M.gguf"),
    )
)
LLAMA_SERVER = os.environ.get("LLAMA_SERVER_BIN") or shutil.which("llama-server") or "llama-server"
CASES_PATH = ROOT / "cases.json"
OUT_JSON = ROOT / "benchmark_results.json"

SYSTEM_PROMPT = (
    "You are DocsGuard Auditor applying the installed github/docs-guard skill rules:\n"
    "- Rule 1 (Accuracy — must fix): Every documented function, CLI flag, endpoint, config key, env var, and field must exist verbatim in source code.\n"
    "- Rule 3 (Behavior & defaults — must fix): Document the code's actual behavior, parameters, defaults, and return shapes.\n"
    "- Rule 5 (Versioning & drift — should fix): Changelogs, versions, and permissions must match current code/manifest.\n\n"
    "Compare [DOC] against [SOURCE] concisely (focus only on explicit mismatches, no edge speculation).\n"
    "Respond ONLY with one valid JSON object matching:\n"
    '{"verdict": "CLEAN" or "DRIFT", "findings": [{"claim_in_doc": "<exact substring from DOC>", '
    '"reality_in_code": "<exact substring from SOURCE>", "rule": "Rule 1|Rule 3|Rule 5"}]}\n'
    'If [DOC] matches [SOURCE] accurately, return {"verdict": "CLEAN", "findings": []}.'
)

def extract_json(raw: str):
    cleaned = raw or ""
    for marker in ("</think>", "[End thinking]"):
        if marker in cleaned:
            cleaned = cleaned.rsplit(marker, 1)[-1]
    cleaned = re.sub(r"<think>.*?</think>", "", cleaned, flags=re.S)
    cleaned = re.sub(r"\[Start thinking\].*?\[End thinking\]", "", cleaned, flags=re.S)
    cleaned = re.sub(r"\[ Prompt:.*", "", cleaned, flags=re.S).strip()

    decoder = json.JSONDecoder()
    valid_objects = []
    for i, ch in enumerate(cleaned):
        if ch != "{":
            continue
        try:
            obj, _ = decoder.raw_decode(cleaned, i)
            if isinstance(obj, dict):
                valid_objects.append(obj)
        except json.JSONDecodeError:
            continue
    for obj in reversed(valid_objects):
        if "verdict" in obj:
            return obj
    return valid_objects[-1] if valid_objects else None

def pick_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])

def wait_for_server(base_url: str, proc: subprocess.Popen, timeout: float = 60.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"llama-server exited early with code {proc.returncode}")
        try:
            with urllib.request.urlopen(f"{base_url}/health", timeout=2.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.25)
    raise TimeoutError("llama-server did not become healthy in time")

def query_server(base_url: str, doc_path: str, doc_text: str, code_path: str, code_text: str):
    prompt = (
        f"Check `{doc_path}` against `{code_path}`.\n\n"
        f"[DOC `{doc_path}`]\n{doc_text}\n\n"
        f"[SOURCE `{code_path}`]\n{code_text}\n\n"
        "Output ONLY JSON:"
    )
    payload = json.dumps({
        "model": MODEL_PATH.name,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.0,
        "max_tokens": 2048,
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/v1/chat/completions",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=120) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    elapsed = round(time.time() - t0, 2)
    msg = data["choices"][0]["message"]
    content = msg.get("content") or ""
    reasoning = msg.get("reasoning_content") or ""
    usage = data.get("usage") or {}
    return content, reasoning, usage, elapsed

def _token_grounded(snippet: str, target: str) -> bool:
    tokens = [tok.strip("`'\",.:;()[]{}") for tok in snippet.split()]
    tokens = [t for t in tokens if len(t) > 2]
    return bool(tokens) and any(t in target for t in tokens)

def verify_grounding(parsed, doc_text: str, code_text: str):
    if not parsed or not isinstance(parsed, dict):
        return False, [], 0, ["Invalid JSON output"]
    verdict = parsed.get("verdict")
    if verdict not in ("CLEAN", "DRIFT"):
        return False, [], 0, [f"Invalid verdict: {verdict}"]
    findings = parsed.get("findings")
    if not isinstance(findings, list):
        return False, [], 0, ["Invalid findings type"]
    verified = []
    exact_pairs = 0
    hallucinations = []
    for f in findings:
        if not isinstance(f, dict):
            hallucinations.append({"raw": f, "reason": "non-dict finding"})
            continue
        claim = str(f.get("claim_in_doc", "")).strip()
        reality = str(f.get("reality_in_code", "")).strip()
        claim_exact = bool(claim) and (claim in doc_text)
        real_exact = bool(reality) and (reality in code_text)
        claim_ok = claim_exact or _token_grounded(claim, doc_text)
        real_ok = real_exact or _token_grounded(reality, code_text)
        if claim_exact and real_exact:
            exact_pairs += 1
        if claim_ok and real_ok:
            verified.append(f)
        else:
            hallucinations.append({"claim": claim, "reality": reality, "claim_ok": claim_ok, "real_ok": real_ok})
    return True, verified, exact_pairs, hallucinations

def main():
    assert MODEL_PATH.exists(), f"Missing model: {MODEL_PATH}"
    cases = json.loads(CASES_PATH.read_text())
    port = pick_free_port()
    base_url = f"http://127.0.0.1:{port}"
    server_cmd = [
        LLAMA_SERVER,
        "-m", str(MODEL_PATH),
        "--host", "127.0.0.1",
        "--port", str(port),
        "-c", "4096",
        "--reasoning-format", "deepseek",
        "--reasoning-budget", "1100",
    ]
    proc = subprocess.Popen(server_cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    results = []
    correct = 0
    json_valid = 0
    hallucination_count = 0
    total_verified_findings = 0
    total_exact_pairs = 0

    try:
        wait_for_server(base_url, proc, timeout=60.0)
        for c in cases:
            content, reasoning, usage, elapsed = query_server(
                base_url, c["doc_path"], c["doc_text"], c["code_path"], c["code_text"]
            )
            parsed = extract_json(content) or extract_json(reasoning)
            valid_struct, verified_findings, exact_pairs, hallucinations = verify_grounding(
                parsed, c["doc_text"], c["code_text"]
            )
            if valid_struct:
                json_valid += 1
            hallucination_count += len(hallucinations)
            total_verified_findings += len(verified_findings)
            total_exact_pairs += exact_pairs
            pred_verdict = parsed.get("verdict") if valid_struct else "PARSE_ERROR"
            is_correct = pred_verdict == c["expected_verdict"]
            if is_correct:
                correct += 1
            row = {
                "id": c["id"],
                "category": c["category"],
                "expected": c["expected_verdict"],
                "predicted": pred_verdict,
                "correct": is_correct,
                "elapsed_sec": elapsed,
                "completion_tokens": usage.get("completion_tokens", 0),
                "verified_findings_count": len(verified_findings),
                "exact_substring_pairs": exact_pairs,
                "hallucinations": hallucinations,
                "parsed": parsed,
                "reasoning_excerpt": reasoning.strip()[:400],
                "raw_content": content.strip()[:600],
            }
            results.append(row)
            print(
                f"[{c['id']}] expected={c['expected_verdict']} pred={pred_verdict} "
                f"ok={is_correct} time={elapsed}s findings={len(verified_findings)} "
                f"exact={exact_pairs} hall={len(hallucinations)}"
            )
            sys.stdout.flush()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()

    summary = {
        "model": MODEL_PATH.name,
        "runtime": LLAMA_SERVER,
        "skill": "github/docs-guard@0.0.0-git.ffa26036b7b5",
        "reasoning_budget": 1100,
        "total_cases": len(cases),
        "json_valid": json_valid,
        "verdict_accuracy": round(correct / len(cases), 4),
        "correct_count": correct,
        "total_verified_findings": total_verified_findings,
        "total_exact_substring_pairs": total_exact_pairs,
        "total_hallucinated_citations": hallucination_count,
        "cases": results,
    }
    OUT_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print("\nSUMMARY:", json.dumps({k: v for k, v in summary.items() if k != "cases"}, ensure_ascii=False))

if __name__ == "__main__":
    main()
