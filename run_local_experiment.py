"""可复现的 Ollama 本地模型推理对比实验。仅使用 Python 标准库。"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_CASES = ROOT / "benchmark_cases.json"
DEFAULT_OUTPUT = ROOT / "experiment_results"


def post_stream(url: str, payload: dict):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    return urllib.request.urlopen(request, timeout=600)


def run_once(base_url: str, model: str, system_prompt: str, prompt: str,
             options: dict, keep_alive: str):
    """经 Ollama /api/chat 流式推理，并收集服务端性能计数。"""
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt},
        ],
        "stream": True,
        "options": options,
        "keep_alive": keep_alive,
    }
    started = time.perf_counter()
    first_token_at = None
    answer_parts = []
    final = {}
    normalized_base = base_url.rstrip("/")
    if normalized_base.endswith("/v1"):
        normalized_base = normalized_base[:-3]
    with post_stream(normalized_base + "/api/chat", payload) as response:
        for raw_line in response:
            if not raw_line.strip():
                continue
            item = json.loads(raw_line.decode("utf-8"))
            content = item.get("message", {}).get("content", "")
            if content:
                if first_token_at is None:
                    first_token_at = time.perf_counter()
                answer_parts.append(content)
            if item.get("done"):
                final = item
    ended = time.perf_counter()
    answer = "".join(answer_parts)
    return {
        "answer": answer,
        "wall_seconds": ended - started,
        "ttft_seconds": (first_token_at - started) if first_token_at else None,
        "prompt_eval_count": final.get("prompt_eval_count"),
        "eval_count": final.get("eval_count"),
        "prompt_eval_seconds": (final.get("prompt_eval_duration", 0) or 0) / 1e9,
        "generation_seconds": (final.get("eval_duration", 0) or 0) / 1e9,
        "load_seconds": (final.get("load_duration", 0) or 0) / 1e9,
        "total_server_seconds": (final.get("total_duration", 0) or 0) / 1e9,
        "tokens_per_second": (
            final["eval_count"] / (final["eval_duration"] / 1e9)
            if final.get("eval_count") and final.get("eval_duration") else None
        ),
        "done_reason": final.get("done_reason"),
    }


def main():
    parser = argparse.ArgumentParser(description="运行固定题集上的 Ollama 模型对比实验")
    parser.add_argument("--models", nargs="+", required=True, help="Ollama 模型标签，如 deepseek-r1:1.5b qwen2.5:3b")
    parser.add_argument("--repeats", type=int, default=3, help="每道题每个模型重复次数，默认3")
    parser.add_argument("--warmups", type=int, default=1, help="每个模型预热次数，不计入结果，默认1")
    parser.add_argument("--temperature", type=float, default=0.0)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--num-predict", type=int, default=512)
    parser.add_argument("--system-prompt", default="你是一个准确、简洁的中文助手。")
    parser.add_argument("--keep-alive", default="5m", help="模型驻留时间；设为 0 可让每次请求后卸载")
    parser.add_argument("--base-url", default=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"), help="Ollama 服务地址")
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.repeats < 1 or args.warmups < 0:
        parser.error("repeats 必须至少为1，warmups不能小于0")

    dataset = json.loads(args.cases.read_text(encoding="utf-8-sig"))
    cases = dataset["cases"]
    experiment_id = dt.datetime.now().strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
    out_dir = args.output_dir / experiment_id
    out_dir.mkdir(parents=True, exist_ok=False)
    options = {"temperature": args.temperature, "seed": args.seed, "num_predict": args.num_predict}
    config = {
        "experiment_id": experiment_id,
        "started_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "dataset_name": dataset.get("dataset_name"),
        "dataset_file": str(args.cases.resolve()),
        "models": args.models,
        "repeats": args.repeats,
        "warmups_per_model": args.warmups,
        "options": options,
        "system_prompt": args.system_prompt,
        "keep_alive": args.keep_alive,
        "base_url": args.base_url,
        "note": "模型版本、Ollama版本、硬件和后台任务会影响表现；请随报告记录环境信息。"
    }
    (out_dir / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
    results = []
    total = len(args.models) * (args.warmups + len(cases) * args.repeats)
    done = 0
    for model in args.models:
        print(f"\n模型：{model}")
        # 预热调用固定首题，不纳入正式结果
        for _ in range(args.warmups):
            done += 1
            try:
                run_once(args.base_url, model, args.system_prompt, cases[0]["prompt"], options, args.keep_alive)
                print(f"  预热 {done}/{total} 完成")
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
                raise SystemExit(f"预热失败（{model}）：{exc}") from exc
        for case in cases:
            for repeat in range(1, args.repeats + 1):
                done += 1
                row = {
                    "experiment_id": experiment_id,
                    "timestamp_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
                    "model": model,
                    "case_id": case["id"],
                    "category": case.get("category", ""),
                    "repeat": repeat,
                    "prompt": case["prompt"],
                }
                try:
                    row.update(run_once(args.base_url, model, args.system_prompt, case["prompt"], options, args.keep_alive))
                    row["status"] = "ok"
                except Exception as exc:
                    row.update({"answer": "", "status": "error", "error": f"{type(exc).__name__}: {exc}"})
                results.append(row)
                print(f"  [{done}/{total}] {case['id']} 第{repeat}次：{row['status']}，耗时 {row.get('wall_seconds', 0):.2f}s")

    jsonl_path = out_dir / "results.jsonl"
    with jsonl_path.open("w", encoding="utf-8") as file:
        for row in results:
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
    csv_path = out_dir / "results.csv"
    columns = ["experiment_id", "timestamp_utc", "model", "case_id", "category", "repeat", "status", "wall_seconds", "ttft_seconds", "prompt_eval_count", "eval_count", "prompt_eval_seconds", "generation_seconds", "load_seconds", "total_server_seconds", "tokens_per_second", "done_reason", "prompt", "answer", "error"]
    with csv_path.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)

    summary = {}
    for model in args.models:
        valid = [r for r in results if r["model"] == model and r["status"] == "ok"]
        summary[model] = {
            "successful_runs": len(valid),
            "failed_runs": sum(r["model"] == model and r["status"] == "error" for r in results),
            "mean_wall_seconds": round(sum(r["wall_seconds"] for r in valid) / len(valid), 4) if valid else None,
            "mean_ttft_seconds": round(sum(r["ttft_seconds"] for r in valid if r["ttft_seconds"] is not None) / len([r for r in valid if r["ttft_seconds"] is not None]), 4) if any(r["ttft_seconds"] is not None for r in valid) else None,
            "mean_tokens_per_second": round(sum(r["tokens_per_second"] for r in valid if r["tokens_per_second"] is not None) / len([r for r in valid if r["tokens_per_second"] is not None]), 4) if any(r["tokens_per_second"] is not None for r in valid) else None,
        }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n完成。结果目录：{out_dir}")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

