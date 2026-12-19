"""
Live API Benchmark Script for Agentic Math Solver.

Distinguishes clearly between:
- HTTP availability / latency (`http_ok_rate`)
- Mathematical correctness against expected reference answers (`math_accuracy`)
"""

import re
import time
from typing import List, Tuple

import requests


def _normalize(text: str) -> str:
    return re.sub(r"\s+", "", text.lower())


def benchmark(base_url: str = "http://localhost:8080", auth_token: str = "test-token") -> None:
    url = f"{base_url.rstrip('/')}/api/v1/chat"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {auth_token}",
    }

    # (question, list of acceptable answer substrings after whitespace stripping)
    cases: List[Tuple[str, List[str]]] = [
        ("Solve 2x + 5 = 15", ["5"]),
        ("Solve for x: x^2 - 5x + 6 = 0", ["2", "3"]),
        ("Find the value of y if 3y - 7 = 14", ["7"]),
        ("Expand (x + 3)(x - 4)", ["x^2-x-12", "x^{2}-x-12", "x**2-x-12"]),
        ("Factorize x^2 - 16", ["(x-4)(x+4)", "(x+4)(x-4)"]),
        ("Find the derivative of x^2 + 3x", ["2x+3", "2*x+3"]),
        ("What is the integral of 2x dx?", ["x^2", "x^{2}", "x**2"]),
        ("Find the limit of (sin x)/x as x approaches 0", ["1"]),
        ("If a train travels 60 mph for 2 hours, how far does it go?", ["120"]),
        ("A rectangle has a length of 10 and a width of 5. What is the area?", ["50"]),
        ("If I buy 3 apples for $2 each, how much do I pay?", ["6"]),
        ("What is 15% of 200?", ["30"]),
        ("Find the hypotenuse of a right triangle with legs 3 and 4.", ["5"]),
        ("What is the value of sin(pi/2)?", ["1"]),
        ("Simplify sin^2(x) + cos^2(x)", ["1"]),
        ("Simplify the fraction 14/28", ["1/2", "\\frac{1}{2}", "0.5"]),
    ]

    latencies = []
    http_ok = 0
    correct = 0

    print(f"Starting benchmark of {len(cases)} questions against {url}...")
    for i, (question, expected_tokens) in enumerate(cases, start=1):
        print(f"[{i}/{len(cases)}] '{question}'")
        payload = {"query": question, "session_id": f"benchmark_{i}"}
        start = time.monotonic()
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=45)
            elapsed = time.monotonic() - start
            latencies.append(elapsed)

            if resp.status_code != 200:
                print(f"  -> HTTP {resp.status_code} ({elapsed:.2f}s): {resp.text[:160]}")
                continue

            http_ok += 1
            answer = resp.json().get("answer", "")
            norm_answer = _normalize(answer)
            is_error = "⚠️" in answer or "encountered an error" in answer.lower()
            matched = (not is_error) and any(_normalize(tok) in norm_answer for tok in expected_tokens)
            if matched:
                correct += 1
                print(f"  -> CORRECT ({elapsed:.2f}s)")
            else:
                print(f"  -> INCORRECT/UNVERIFIED ({elapsed:.2f}s): expected {expected_tokens}")
        except Exception as e:
            print(f"  -> ERROR: {e}")

    print("\n=== BENCHMARK RESULTS ===")
    print(f"HTTP 200 Rate: {http_ok}/{len(cases)} ({http_ok / len(cases) * 100:.1f}%)")
    print(f"Answer Match Rate: {correct}/{len(cases)} ({correct / len(cases) * 100:.1f}%)")
    if latencies:
        print(f"Average Latency: {sum(latencies) / len(latencies):.2f}s")
    print("Note: Substring matching is a smoke heuristic; verify full steps with SymPy or human review.")


if __name__ == "__main__":
    benchmark()
