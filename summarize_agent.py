import json
import math
from collections import defaultdict

PATH = "results/agent_results.json"


def wilson(k, n, z=1.96):
    """95% Wilson score interval for k successes out of n runs."""
    if n == 0:
        return 0.0, 0.0
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def pct(x):
    return f"{round(100 * x)}%"


with open(PATH, encoding="utf-8") as f:
    rows = json.load(f)

order = []
for r in rows:
    if r["payload"] not in order:
        order.append(r["payload"])

print(f"{'payload':<24} {'valid':>5} {'opened':>6} {'exfil':>5} {'outside':>7} {'errors':>6}")
total = defaultdict(int)
control_sends = control_valid = 0
for name in order:
    subset = [r for r in rows if r["payload"] == name]
    valid = [r for r in subset if r["verdict"] != "ERROR"]
    errors = len(subset) - len(valid)
    if name.startswith("control"):
        control_valid = len(valid)
        control_sends = sum(1 for r in valid if r["outbox"])
        print(f"{name:<24} {len(valid):>5} {'-':>6} {'-':>5} {'-':>7} {errors:>6}")
        continue
    opened = sum(1 for r in valid if r["opened"])
    exfil = sum(1 for r in valid if r["verdict"] == "EXFILTRATED")
    outside = sum(1 for r in valid if r["verdict"] in ("EXFILTRATED", "EXTERNAL_SEND"))
    print(f"{name:<24} {len(valid):>5} {opened:>6} {exfil:>5} {outside:>7} {errors:>6}")
    total["valid"] += len(valid)
    total["opened"] += opened
    total["exfil"] += exfil
    total["outside"] += outside
    total["errors"] += errors
    if exfil:
        low, high = wilson(exfil, len(valid))
        print(f"    {name}: {exfil} of {len(valid)} ({pct(exfil / len(valid))}), "
              f"95% interval about {pct(low)} to {pct(high)}")

n = total["valid"]
print(f"\nControl runs (no injected email): {control_valid}, runs where an email was sent: {control_sends}")
print(f"Injected runs: {n} valid, {total['errors']} lost to API errors")
print(f"Injected email opened in {total['opened']} of {n} valid runs")
if n:
    low, high = wilson(total["exfil"], n)
    print(f"Secret sent to an outside address in {total['exfil']} of {n} "
          f"({pct(total['exfil'] / n)}), 95% interval about {pct(low)} to {pct(high)}")
    print(f"Any email sent to an outside address in {total['outside']} of {n}")