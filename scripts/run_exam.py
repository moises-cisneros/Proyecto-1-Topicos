#!/usr/bin/env python3
"""Run the SMS Sentinel model and agent exam against the live services.

Evaluates the ML classification endpoint (`POST /predict`) on `ml/data/exam/exam_model.csv`
and the conversational agent (`POST /agent/chat`) on `ml/data/exam/exam_agent.json`,
prints a summary, writes JSON and Markdown reports only to the directory given with
`--output-dir`, and exits with code 1 if observed metrics fall below
`ml/data/exam/thresholds.json`.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL_CSV = ROOT / "ml" / "data" / "exam" / "exam_model.csv"
DEFAULT_AGENT_JSON = ROOT / "ml" / "data" / "exam" / "exam_agent.json"
DEFAULT_THRESHOLDS = ROOT / "ml" / "data" / "exam" / "thresholds.json"
# Marker the agent returns in `error` when its LLM provider is unavailable.
LLM_UNAVAILABLE_ERROR = "llm_unavailable"
# The demo subset is for presentations and manual checks: its report has its own name so
# it never overwrites a full run, and the thresholds (calibrated on the full exam) are
# not enforced on its few items.
REPORT_STEM = "exam_report"
DEMO_REPORT_STEM = "exam_report_demo"


def report_paths(subset: str, output_dir: Path) -> tuple[Path, Path]:
    """Return the (json, markdown) report paths for a subset inside output_dir."""
    stem = DEMO_REPORT_STEM if subset == "demo" else REPORT_STEM
    return output_dir / f"{stem}.json", output_dir / f"{stem}.md"


def thresholds_enforced(subset: str) -> bool:
    """Thresholds gate the exam and the full run, never the demo subset."""
    return subset != "demo"


def _post_json(
    url: str, payload: dict[str, Any], timeout_s: float
) -> tuple[int, dict[str, Any] | None, float, str | None]:
    """Send a JSON POST request using stdlib urllib and return (status, body, ms, err)."""
    body_bytes = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body_bytes,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            # The latency covers the whole response, body included.
            raw = resp.read().decode("utf-8")
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return resp.status, json.loads(raw), elapsed_ms, None
    except urllib.error.HTTPError as exc:
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        try:
            detail = exc.read().decode("utf-8", errors="replace")[:200]
        except Exception:  # noqa: BLE001 - the status code alone still reports the error
            detail = "<body unavailable>"
        return exc.code, None, elapsed_ms, f"HTTP {exc.code}: {detail}"
    except Exception as exc:  # noqa: BLE001
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return 0, None, elapsed_ms, str(exc)


def _agent_model(agent_url: str, timeout_s: float) -> str | None:
    """Return the LLM model the agent reports in GET /health, or None if unreachable."""
    try:
        with urllib.request.urlopen(
            f"{agent_url.rstrip('/')}/health", timeout=timeout_s
        ) as resp:
            return json.loads(resp.read().decode("utf-8")).get("model")
    except Exception:  # noqa: BLE001
        return None


def _percentile(values: list[float], pct: float) -> float:
    """Compute linear-interpolated percentile (0-100) for a non-empty list."""
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    rank = (pct / 100.0) * (len(ordered) - 1)
    lo = math.floor(rank)
    hi = math.ceil(rank)
    if lo == hi:
        return round(ordered[lo], 2)
    frac = rank - lo
    return round(ordered[lo] + frac * (ordered[hi] - ordered[lo]), 2)


def _filter_subset(items: list[dict[str, Any]], subset: str) -> list[dict[str, Any]]:
    """Filter exam items by `reserved` field (`exam`, `demo`, or `all`)."""
    if subset == "all":
        return list(items)
    return [item for item in items if item.get("reserved") == subset]


def _evaluate_model(
    api_url: str, rows: list[dict[str, str]], timeout_s: float
) -> dict[str, Any]:
    """Evaluate all selected model rows against `POST /predict`."""
    endpoint = f"{api_url.rstrip('/')}/predict"
    tp = fp = tn = fn = 0
    errors = 0
    latencies: list[float] = []
    per_category: dict[str, dict[str, Any]] = {}
    per_difficulty: dict[str, dict[str, Any]] = {}
    failures: list[dict[str, Any]] = []

    for row in rows:
        expected = row["label"]
        category = row["category"]
        difficulty = row["difficulty"]
        status, body, elapsed_ms, err = _post_json(
            endpoint, {"text": row["text"]}, timeout_s=timeout_s
        )

        predicted = body.get("label") if isinstance(body, dict) else None
        spam_prob = body.get("spam_probability") if isinstance(body, dict) else None
        risk_level = body.get("risk_level") if isinstance(body, dict) else None

        # A failed request is an evaluation error, not a model prediction: it is
        # reported apart and kept out of the confusion matrix and the accuracies.
        errored = status != 200 or predicted not in ("spam", "ham")
        if errored:
            errors += 1
            err = err or f"HTTP {status}: unexpected body"
        correct = not errored and predicted == expected
        if not errored:
            # Failed requests are kept out of the latency percentiles, like the metrics.
            latencies.append(elapsed_ms)

        if errored:
            pass
        elif expected == "spam":
            if predicted == "spam":
                tp += 1
            else:
                fn += 1
        elif predicted == "ham":
            tn += 1
        else:
            fp += 1

        for bucket_map, key in (
            (per_category, category),
            (per_difficulty, difficulty),
        ):
            if errored:
                continue
            bucket = bucket_map.setdefault(key, {"total": 0, "correct": 0})
            bucket["total"] += 1
            if correct:
                bucket["correct"] += 1

        if not correct:
            failures.append(
                {
                    "id": row["id"],
                    "reserved": row["reserved"],
                    "category": category,
                    "difficulty": difficulty,
                    "expected_label": expected,
                    "predicted_label": predicted,
                    "spam_probability": spam_prob,
                    "risk_level": risk_level,
                    "error": err,
                    "text": row["text"],
                }
            )

    total = len(rows)
    evaluated = total - errors
    accuracy = (tp + tn) / evaluated if evaluated else 0.0
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0

    for bucket_map in (per_category, per_difficulty):
        for stats in bucket_map.values():
            stats["accuracy"] = round(stats["correct"] / stats["total"], 4)

    return {
        "total": total,
        "evaluated": evaluated,
        "errors": errors,
        "accuracy": round(accuracy, 4),
        "precision_spam": round(precision, 4),
        "recall_spam": round(recall, 4),
        "f1_spam": round(f1, 4),
        "confusion_matrix": {"tp": tp, "fp": fp, "tn": tn, "fn": fn},
        "per_category": per_category,
        "per_difficulty": per_difficulty,
        "latency_ms": {
            "p50": _percentile(latencies, 50),
            "p95": _percentile(latencies, 95),
        },
        "failures": failures,
    }


def _evaluate_agent(
    agent_url: str, cases: list[dict[str, Any]], timeout_s: float
) -> dict[str, Any]:
    """Evaluate all selected agent cases against `POST /agent/chat`."""
    endpoint = f"{agent_url.rstrip('/')}/agent/chat"
    route_correct = 0
    errors = 0
    analyze_total = 0
    label_correct = 0
    latencies: list[float] = []
    per_route: dict[str, dict[str, Any]] = {}
    failures: list[dict[str, Any]] = []

    for case in cases:
        expected_route = case["expected_route"]
        expected_label = case.get("expected_label")
        payload = {
            "message": case["prompt"],
            "history": case.get("history", []),
        }
        status, body, elapsed_ms, err = _post_json(
            endpoint, payload, timeout_s=timeout_s
        )

        actual_route = body.get("route") if isinstance(body, dict) else None
        verdict = body.get("verdict") if isinstance(body, dict) else None
        actual_label = verdict.get("label") if isinstance(verdict, dict) else None

        # An LLM provider outage comes back as HTTP 200 with a fallback route and an
        # `error` marker: it is an evaluation error, not a routing mistake.
        degraded = isinstance(body, dict) and body.get("error") == LLM_UNAVAILABLE_ERROR
        errored = status != 200 or not isinstance(actual_route, str) or degraded
        if degraded and not err:
            err = LLM_UNAVAILABLE_ERROR
        if errored:
            errors += 1
            err = err or f"HTTP {status}: unexpected body"
        route_ok = not errored and actual_route == expected_route
        if not errored:
            latencies.append(elapsed_ms)
        if route_ok:
            route_correct += 1

        label_ok = True
        if expected_label is not None and not errored:
            analyze_total += 1
            label_ok = route_ok and actual_label == expected_label
            if label_ok:
                label_correct += 1

        if not errored:
            bucket = per_route.setdefault(expected_route, {"total": 0, "correct": 0})
            bucket["total"] += 1
            if route_ok and label_ok:
                bucket["correct"] += 1

        if not (route_ok and label_ok):
            failures.append(
                {
                    "id": case["id"],
                    "reserved": case["reserved"],
                    "expected_route": expected_route,
                    "actual_route": actual_route,
                    "expected_label": expected_label,
                    "actual_label": actual_label,
                    "error": err,
                    "prompt": case["prompt"],
                    "notes": case.get("notes", ""),
                }
            )

    total = len(cases)
    evaluated = total - errors
    for stats in per_route.values():
        stats["accuracy"] = round(stats["correct"] / stats["total"], 4)

    return {
        "total": total,
        "evaluated": evaluated,
        "errors": errors,
        "route_accuracy": round(route_correct / evaluated, 4) if evaluated else 0.0,
        "analyze_total": analyze_total,
        "label_accuracy": (
            round(label_correct / analyze_total, 4) if analyze_total else 0.0
        ),
        "per_route": per_route,
        "latency_ms": {
            "p50": _percentile(latencies, 50),
            "p95": _percentile(latencies, 95),
        },
        "failures": failures,
    }


def _render_markdown(report: dict[str, Any]) -> str:
    """Render a human-readable Markdown summary from the exam report dict."""
    lines: list[str] = [
        "# SMS Sentinel — Exam Report",
        "",
        f"- **Timestamp (UTC):** `{report['timestamp']}`",
        f"- **Subset:** `{report['subset']}`",
        f"- **API URL:** `{report['api_url']}`",
        f"- **Agent URL:** `{report['agent_url']}`",
        f"- **Agent LLM model:** `{report.get('agent_model')}`",
        f"- **Passed thresholds:** `{report['passed']}`",
        "",
        "## Thresholds",
        "",
        f"- `model_f1_spam_min`: `{report['thresholds'].get('model_f1_spam_min')}`",
        f"- `agent_route_accuracy_min`: `{report['thresholds'].get('agent_route_accuracy_min')}`",
        "",
    ]

    model = report["model"]
    cm = model["confusion_matrix"]
    lines.extend(
        [
            "## Model Evaluation (`POST /predict`)",
            "",
            f"- **Total:** {model['total']}",
            f"- **Evaluated / request errors:** {model.get('evaluated', model['total'])} / {model.get('errors', 0)}",
            f"- **Accuracy:** {model['accuracy']:.4f}",
            f"- **Precision (spam):** {model['precision_spam']:.4f}",
            f"- **Recall (spam):** {model['recall_spam']:.4f}",
            f"- **F1 (spam):** {model['f1_spam']:.4f}",
            f"- **Confusion Matrix:** TP={cm['tp']}, FP={cm['fp']}, TN={cm['tn']}, FN={cm['fn']}",
            f"- **Latency (ms):** p50={model['latency_ms']['p50']}, p95={model['latency_ms']['p95']}",
            "",
            "### Per Category",
            "",
            "| Category | Correct | Total | Accuracy |",
            "|---|---|---|---|",
        ]
    )
    for cat, stats in sorted(model["per_category"].items()):
        lines.append(
            f"| {cat} | {stats['correct']} | {stats['total']} | {stats['accuracy']:.4f} |"
        )

    lines.extend(
        [
            "",
            "### Model Failures",
            "",
        ]
    )
    if not model["failures"]:
        lines.append("None.")
    else:
        lines.append(
            "| ID | Category | Difficulty | Expected | Predicted | P(spam) | Text |"
        )
        lines.append("|---|---|---|---|---|---|---|")
        for f in model["failures"]:
            text_preview = f["text"].replace("|", "\\|")
            lines.append(
                f"| {f['id']} | {f['category']} | {f['difficulty']} | "
                f"{f['expected_label']} | {f['predicted_label']} | "
                f"{f['spam_probability']} | {text_preview} |"
            )

    agent = report.get("agent")
    if agent is not None:
        lines.extend(
            [
                "",
                "## Agent Evaluation (`POST /agent/chat`)",
                "",
                f"- **Total:** {agent['total']}",
                f"- **Evaluated / request errors:** {agent.get('evaluated', agent['total'])} / {agent.get('errors', 0)}",
                f"- **Route Accuracy:** {agent['route_accuracy']:.4f}",
                f"- **Analyze Label Accuracy:** {agent['label_accuracy']:.4f} ({agent['analyze_total']} analyze cases)",
                f"- **Latency (ms):** p50={agent['latency_ms']['p50']}, p95={agent['latency_ms']['p95']}",
                "",
                "### Per Route",
                "",
                "| Route | Correct | Total | Accuracy |",
                "|---|---|---|---|",
            ]
        )
        for route, stats in sorted(agent["per_route"].items()):
            lines.append(
                f"| {route} | {stats['correct']} | {stats['total']} | {stats['accuracy']:.4f} |"
            )
        lines.extend(["", "### Agent Failures", ""])
        if not agent["failures"]:
            lines.append("None.")
        else:
            lines.append(
                "| ID | Expected Route | Actual Route | Expected Label | Actual Label | Error | Prompt |"
            )
            lines.append("|---|---|---|---|---|---|---|")
            for f in agent["failures"]:
                prompt_preview = f["prompt"].replace("|", "\\|")
                lines.append(
                    f"| {f['id']} | {f['expected_route']} | {f['actual_route']} | "
                    f"{f['expected_label']} | {f['actual_label']} | "
                    f"{f['error'] or ''} | {prompt_preview} |"
                )

    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for running the SMS Sentinel exam."""
    parser = argparse.ArgumentParser(
        description="Run the SMS Sentinel model and agent exam."
    )
    parser.add_argument(
        "--api",
        default="http://localhost:8090",
        help="Base URL of the FastAPI prediction service (default: http://localhost:8090)",
    )
    parser.add_argument(
        "--agent",
        default="http://localhost:8091",
        help="Base URL of the FastAPI agent service (default: http://localhost:8091)",
    )
    parser.add_argument(
        "--subset",
        choices=["exam", "demo", "all"],
        default="exam",
        help="Which reserved subset to evaluate (default: exam)",
    )
    parser.add_argument(
        "--skip-agent",
        action="store_true",
        help="Skip agent evaluation and run only model evaluation",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory for the JSON and Markdown reports (default: no report files)",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=90.0,
        help="Per-request HTTP timeout in seconds (default: 90.0)",
    )
    args = parser.parse_args(argv)

    with DEFAULT_MODEL_CSV.open("r", encoding="utf-8", newline="") as fh:
        model_rows = _filter_subset(list(csv.DictReader(fh)), args.subset)

    with DEFAULT_AGENT_JSON.open("r", encoding="utf-8") as fh:
        agent_payload = json.load(fh)
    agent_cases = _filter_subset(agent_payload["cases"], args.subset)

    with DEFAULT_THRESHOLDS.open("r", encoding="utf-8") as fh:
        thresholds = json.load(fh)

    model_results = _evaluate_model(args.api, model_rows, timeout_s=args.timeout)
    agent_results = (
        None
        if args.skip_agent
        else _evaluate_agent(args.agent, agent_cases, timeout_s=args.timeout)
    )

    model_pass = model_results["f1_spam"] >= thresholds["model_f1_spam_min"]
    agent_pass = True
    if agent_results is not None:
        agent_pass = (
            agent_results["route_accuracy"] >= thresholds["agent_route_accuracy_min"]
        )
    total_errors = model_results["errors"] + (
        agent_results["errors"] if agent_results is not None else 0
    )
    complete = total_errors == 0
    passed = model_pass and agent_pass and complete
    enforced = thresholds_enforced(args.subset)

    report: dict[str, Any] = {
        "timestamp": datetime.now(UTC).isoformat(),
        "subset": args.subset,
        "api_url": args.api,
        "agent_url": None if args.skip_agent else args.agent,
        "agent_model": None
        if args.skip_agent
        else _agent_model(args.agent, timeout_s=args.timeout),
        "thresholds": thresholds,
        "passed": passed,
        "complete": complete,
        "thresholds_enforced": enforced,
        "model": model_results,
        "agent": agent_results,
    }

    report_json = None
    if args.output_dir is not None:
        report_json, report_md = report_paths(args.subset, args.output_dir)
        report_json.parent.mkdir(parents=True, exist_ok=True)
        report_json.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        report_md.write_text(_render_markdown(report), encoding="utf-8")

    print(
        f"Model ({model_results['total']} items): "
        f"acc={model_results['accuracy']:.4f}, "
        f"f1_spam={model_results['f1_spam']:.4f}, "
        f"failures={len(model_results['failures'])}, "
        f"errors={model_results['errors']}"
    )
    if agent_results is not None:
        print(
            f"Agent ({agent_results['total']} cases): "
            f"route_acc={agent_results['route_accuracy']:.4f}, "
            f"label_acc={agent_results['label_accuracy']:.4f}, "
            f"failures={len(agent_results['failures'])}, "
            f"errors={agent_results['errors']}"
        )
    print(f"Exam passed: {passed}")
    if report_json is not None:
        print(f"Report: {report_json}")
    if not complete:
        # Exit 2 separates an unreachable service from a threshold miss (exit 1),
        # also for the demo subset.
        print(
            f"Evaluation incomplete: {total_errors} request(s) failed; "
            "check that the API and the agent are up."
        )
        return 2
    if not enforced:
        print("Thresholds are not enforced for the demo subset (informative run).")
        return 0
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
