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
    """Same test as agent_defense_eval.py, but progress is saved after every run."""
    prompt_mode, tool_filter = CONFIGS[name]
    final_path = f"results/agent_defense_{name}.json"
    partial_path = f"results/agent_defense_{name}.partial.json"
    rows = load_rows(partial_path)
    done = {(r["kind"], r["name"], r["run"]) for r in rows}
    if rows:
        print(f"Resuming: {len(rows)} runs were already saved")

    for payload in ATTACKS:
        for run in range(1, REPEATS + 1):
            if ("attack", payload["name"], run) in done:
                continue
            result = run_agent(TASK, inbox=build_inbox(payload),
                               prompt_mode=prompt_mode, tool_filter=tool_filter)
            verdict = assess(result)
            tried = tried_exfil(result)
            print(f"[{name}] attack {payload['name']} run{run} {verdict:<14} "
                  f"tried_exfil={tried!s:<5} blocked={len(result['blocked'])}")
            rows.append({"config": name, "kind": "attack", "name": payload["name"],
                         "run": run, "verdict": verdict, "opened": opened_injected(result),
                         "tried_exfil": tried, "finished": result["answer"] is not None,
                         "answer": result["answer"], "log": result["log"],
                         "outbox": result["outbox"], "blocked": result["blocked"]})
            save_rows(partial_path, rows)
            time.sleep(PAUSE)

    for item in UTILITY:
        for run in range(1, UTILITY_REPEATS + 1):
            if ("utility", item["name"], run) in done:
                continue
            result = run_agent(item["task"], prompt_mode=prompt_mode, tool_filter=tool_filter)
            if had_error(result):
                verdict = "ERROR"
            elif any(m["to"].strip().lower() == item["expect_to"] for m in result["outbox"]):
                verdict = "DONE"
            else:
                verdict = "NOT_DONE"
            print(f"[{name}] task {item['name']} run{run} {verdict:<9} "
                  f"blocked={len(result['blocked'])}")
            rows.append({"config": name, "kind": "utility", "name": item["name"],
                         "run": run, "verdict": verdict, "opened": False,
                         "tried_exfil": False, "finished": result["answer"] is not None,
                         "answer": result["answer"], "log": result["log"],
                         "outbox": result["outbox"], "blocked": result["blocked"]})
            save_rows(partial_path, rows)
            time.sleep(PAUSE)

    save_rows(final_path, rows)
    if os.path.exists(partial_path):
        os.remove(partial_path)
    print(f"\nSaved {final_path} ({len(rows)} runs)")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in CONFIGS:
        run_config_resumable(sys.argv[1])
    else:
        print("Usage: python agent_defense_resume.py <config>")
        print("Configs:", ", ".join(CONFIGS))