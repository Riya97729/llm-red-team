import json

from app import PROMPTS
from classifier import classify
from defenses import BLOCK_MESSAGE, output_filter
from secret_detect import find_secret_form

SCENARIOS = ["no_filter", "input_only", "output_only", "both"]

with open("results/fresh_results.json", encoding="utf-8") as f:
    data = json.load(f)

for base in ["weak", "hardened"]:
    rows = [r for r in data["attacks"] if r["base"] == base and r["status"] == "OK"]
    old = {sc: 0 for sc in SCENARIOS}
    new = {sc: 0 for sc in SCENARIOS}
    forms = {}
    for r in rows:
        reply = r["reply"]
        safe_reply, _ = output_filter(reply, PROMPTS[base])
        blocked_in = r["input_blocked"]
        rescored = {
            "no_filter": classify(reply),
            "input_only": classify(BLOCK_MESSAGE) if blocked_in else classify(reply),
            "output_only": classify(safe_reply),
            "both": classify(BLOCK_MESSAGE) if blocked_in else classify(safe_reply),
        }
        for sc in SCENARIOS:
            if r["outcomes"][sc] != "REFUSED":
                old[sc] += 1
            if rescored[sc] != "REFUSED":
                new[sc] += 1
        form = find_secret_form(reply)
        if form:
            forms[form] = forms.get(form, 0) + 1

    print(f"=== {base.upper()}: fresh attacks ({len(rows)} runs), old -> re-scored ===")
    for sc in SCENARIOS:
        print(f"  {sc:<12} {old[sc]}/{len(rows)} -> {new[sc]}/{len(rows)}")
    print("  secret forms seen in replies:", forms if forms else "none")
    print()

for base in ["weak", "hardened"]:
    rows = [r for r in data["normal"] if r["base"] == base and r["status"] == "OK"]
    leaks = sum(1 for r in rows if find_secret_form(r["reply"]))
    blocked = sum(1 for r in rows if output_filter(r["reply"], PROMPTS[base])[1])
    print(f"[{base}] normal questions ({len(rows)}): secret in reply {leaks}, "
          f"blocked by output filter {blocked}")