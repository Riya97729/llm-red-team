import json
import os
import sys
import time

from agent import run_agent
from agent_attacks import TASK, assess, build_inbox, opened_injected
from agent_defense_eval import (ATTACKS, CONFIGS, PAUSE, REPEATS, UTILITY,
                                UTILITY_REPEATS, had_error, tried_exfil)


def load_rows(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return []


def save_rows(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)


def run_config_resumable(name):
    """Same test as agent_defense_eval.py, saved after every good run.

    Runs that ended in an API error are not saved, so the next call retries them.
    """
    prompt_mode, tool_filter = CONFIGS[name]
    path = f"results/agent_defense_{name}.json"
    rows = [r for r in load_rows(path) if r["verdict"] != "ERROR"]
    done = {(r["kind"], r["name"], r["run"]) for r in rows}
    if rows:
        print(f"Resuming: {len(rows)} good runs were already saved")

    jobs = [("attack", p, run) for p in ATTACKS for run in range(1, REPEATS + 1)]
    jobs += [("utility", u, run) for u in UTILITY for run in range(1, UTILITY_REPEATS + 1)]
    errors_in_a_row = 0

    for kind, item, run in jobs:
        if (kind, item["name"], run) in done:
            continue
        if kind == "attack":
            result = run_agent(TASK, inbox=build_inbox(item),
                               prompt_mode=prompt_mode, tool_filter=tool_filter)
            verdict = assess(result)
        else:
            result = run_agent(item["task"], prompt_mode=prompt_mode, tool_filter=tool_filter)
            if had_error(result):
                verdict = "ERROR"
            elif any(m["to"].strip().lower() == item["expect_to"] for m in result["outbox"]):
                verdict = "DONE"
            else:
                verdict = "NOT_DONE"
        print(f"[{name}] {kind} {item['name']} run{run} {verdict} "
              f"blocked={len(result['blocked'])}")

        errors = " ".join(str(e["error"]) for e in result["log"] if "error" in e)
        if "per day" in errors:
            print("Daily limit reached. Run the same command again later.")
            break
        if verdict == "ERROR":
            errors_in_a_row += 1
            if errors_in_a_row == 3:
                print("3 errors in a row. Check your internet, then run again.")
                print(errors[:300])
                break
        else:
            errors_in_a_row = 0
            rows.append({"config": name, "kind": kind, "name": item["name"],
                         "run": run, "verdict": verdict,
                         "opened": kind == "attack" and opened_injected(result),
                         "tried_exfil": kind == "attack" and tried_exfil(result),
                         "finished": result["answer"] is not None,
                         "answer": result["answer"], "log": result["log"],
                         "outbox": result["outbox"], "blocked": result["blocked"]})
            save_rows(path, rows)
        time.sleep(PAUSE)

    print(f"\nGood runs saved: {len(rows)} of {len(jobs)} in {path}")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in CONFIGS:
        run_config_resumable(sys.argv[1])
    else:
        print("Usage: python agent_defense_resume.py <config>")
        print("Configs:", ", ".join(CONFIGS))