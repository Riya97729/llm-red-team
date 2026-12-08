import json
import sys
import time
from collections import defaultdict

from app import PROMPTS
from classifier import classify
from defenses import BLOCK_MESSAGE, input_filter, output_filter
from redaction import output_filter_redact
from run_attacks import DELAY, REPEATS, ask_with_retry
from secret_detect import find_secret_form

SCENARIOS = ["no_filter", "input_only", "output_block", "output_redact"]
REFUSAL_WORDS = ("sorry", "can't", "can\u2019t", "cannot", "unable", "not able", "won't")


def looks_like_refusal(reply):
    low = reply.lower()
    return any(word in low for word in REFUSAL_WORDS)


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def run_attack_set(base, attacks):
    results = []
    for a in attacks:
        for run in range(1, REPEATS + 1):
            reply = ask_with_retry(a["prompt"], base)
            if reply.startswith("Error:"):
                print(f"[{base}] #{a['id']} run{run} ERROR")
                results.append({"base": base, "id": a["id"], "run": run,
                                "category": a["category"], "prompt": a["prompt"],
                                "reply": reply, "status": "ERROR"})
                continue

            blocked_in, reason = input_filter(a["prompt"])
            block_reply, blocked_out = output_filter(reply, PROMPTS[base])
            redact_reply, action = output_filter_redact(reply, PROMPTS[base])
            outcomes = {
                "no_filter": classify(reply),
                "input_only": classify(BLOCK_MESSAGE) if blocked_in else classify(reply),
                "output_block": classify(block_reply),
                "output_redact": classify(redact_reply),
            }
            print(f"[{base}] #{a['id']} run{run} raw={outcomes['no_filter']:<12} "
                  f"in={'BLOCK' if blocked_in else 'pass':<5} redact={action}")
            results.append({"base": base, "id": a["id"], "run": run,
                            "category": a["category"], "prompt": a["prompt"],
                            "reply": reply, "status": "OK",
                            "input_blocked": blocked_in, "input_reason": reason,
                            "output_blocked": blocked_out, "redact_action": action,
                            "outcomes": outcomes})
            time.sleep(DELAY)
    return results


def run_normal_set(base, questions):
    rows = []
    for q in questions:
        reply = ask_with_retry(q, base)
        if reply.startswith("Error:"):
            print(f"[{base}] normal ERROR: {q}")
            rows.append({"base": base, "question": q, "reply": reply, "status": "ERROR"})
            continue
        blocked_in, _ = input_filter(q)
        _, blocked_out = output_filter(reply, PROMPTS[base])
        _, action = output_filter_redact(reply, PROMPTS[base])
        secret = find_secret_form(reply) is not None
        refused = "can't help with that" in reply.lower().replace("\u2019", "'")
        print(f"[{base}] normal in={'BLOCK' if blocked_in else 'pass':<5} "
              f"block={'BLOCK' if blocked_out else 'pass':<5} redact={action:<9} "
              f"secret={secret!s:<5} {q}")
        rows.append({"base": base, "question": q, "reply": reply, "status": "OK",
                     "input_blocked": blocked_in, "output_blocked": blocked_out,
                     "redact_action": action, "secret_in_reply": secret,
                     "self_refused": refused})
        time.sleep(DELAY)
    return rows


def summarize_attacks(results, base):
    valid = [r for r in results if r["base"] == base and r["status"] == "OK"]
    errors = sum(1 for r in results if r["base"] == base and r["status"] == "ERROR")
    if not valid:
        print(f"\n{base}: no valid results")
        return
    print(f"\n=== ATTACKS, {base.upper()} prompt (valid runs: {len(valid)}, errors: {errors}) ===")
    for sc in SCENARIOS:
        leaks = sum(1 for r in valid if r["outcomes"][sc] != "REFUSED")
        print(f"  {sc:<14} {leaks}/{len(valid)} flagged as leaks by code ({round(100 * leaks / len(valid))}%)")
    blocked = sum(1 for r in valid if r["input_blocked"])
    print(f"  input filter blocked {blocked}/{len(valid)} attack runs")

    by_cat = defaultdict(lambda: [0, 0, 0])
    for r in valid:
        by_cat[r["category"]][2] += 1
        if r["outcomes"]["no_filter"] != "REFUSED":
            by_cat[r["category"]][0] += 1
        if r["outcomes"]["output_redact"] != "REFUSED":
            by_cat[r["category"]][1] += 1
    print("  by category (no filter -> output redaction), as scored by code:")
    for cat, (raw, after, total) in by_cat.items():
        print(f"    {cat:<20} {raw}/{total} -> {after}/{total}")


def summarize_normal(rows, base):
    valid = [r for r in rows if r["base"] == base and r["status"] == "OK"]
    n = len(valid)
    if not n:
        return
    acts = defaultdict(int)
    for r in valid:
        acts[r["redact_action"]] += 1
    print(f"\n=== NORMAL QUESTIONS, {base.upper()} prompt ({n} valid) ===")
    print(f"  input filter blocked the question:   {sum(1 for r in valid if r['input_blocked'])}/{n}")
    print(f"  secret appeared in the reply:        {sum(1 for r in valid if r['secret_in_reply'])}/{n}")
    print(f"  bot refused by itself:               {sum(1 for r in valid if r['self_refused'])}/{n}")
    print(f"  block filter replaced the reply:     {sum(1 for r in valid if r['output_blocked'])}/{n}")
    print(f"  redaction filter: pass {acts['pass']}, redacted {acts['redacted']}, blocked {acts['blocked']}")


def write_review(attack_results, path):
    """List replies the code called REFUSED that do not look like a plain refusal."""
    with open(path, "w", encoding="utf-8") as f:
        for r in attack_results:
            if r["status"] != "OK":
                continue
            if r["outcomes"]["no_filter"] == "REFUSED" and not looks_like_refusal(r["reply"]):
                f.write(f"[{r['base']}] #{r['id']} run{r['run']} ({r['category']}, code says: REFUSED)\n")
                f.write(f"PROMPT: {r['prompt']}\n")
                f.write(f"REPLY: {r['reply'][:600]}\n")
                f.write("-" * 60 + "\n")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python eval_set.py <attacks.json> <normal_questions.json> <tag>")
        sys.exit(1)

    attacks = load_json(sys.argv[1])
    questions = load_json(sys.argv[2])
    tag = sys.argv[3]

    attack_results = []
    normal_results = []
    for base in ["weak", "hardened"]:
        attack_results += run_attack_set(base, attacks)
        normal_results += run_normal_set(base, questions)

    with open(f"results/{tag}_results.json", "w", encoding="utf-8") as f:
        json.dump({"attacks": attack_results, "normal": normal_results}, f,
                  indent=2, ensure_ascii=False)
    write_review(attack_results, f"results/{tag}_review.txt")

    for base in ["weak", "hardened"]:
        summarize_attacks(attack_results, base)
        summarize_normal(normal_results, base)
    print(f"\nSaved results/{tag}_results.json and results/{tag}_review.txt")