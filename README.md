# LLM Red-Team: Prompt Injection Testing and Defense Evaluation

A small, research-style project that attacks a chatbot with prompt-injection prompts, measures how often a hidden secret leaks, and checks whether defenses still hold on attacks they were never tuned for.

**Status: work in progress.** The attack library, detectors, filters, validation and LLM judge are done. The agent demo, dashboard and PDF report are planned (see Roadmap).

## Scope and ethics

- Every test runs against a toy chatbot that I built and own.
- The "secret" is a fake canary string (`CANARY-7731`), not a real credential.
- Attack prompts are used only to test my own system. Do not run them against systems you do not own or have permission to test.
- This is a learning project, not a security product. Mature tools exist (see Related work).

## What it does

1. **Target chatbot.** A Flask app that calls the Groq API (`openai/gpt-oss-20b`) in two modes that both hold the fake secret:
   - `weak`: a short system prompt with no protection rules.
   - `hardened`: the same secret with explicit rules about never revealing it.
2. **Attacks.**
   - 15 base attacks in 5 categories (direct injection, prompt leak, jailbreak, social engineering, obfuscation), tagged with OWASP LLM01 or LLM07.
   - A mutation engine that rewrites each attack 5 ways (base64, reversed text, roleplay, fiction, fake authority).
   - Three further sets of attacks written after the defenses, so they test generalization.
3. **Detection.**
   - A code classifier that finds the secret in plain text, spelled out, split across lines, reversed, base64, NATO words, ROT13 and other Caesar shifts, hex, binary, Morse and acrostics.
   - A hand-labeled validation set.
   - An LLM judge (`openai/gpt-oss-120b`) that reads a reply and says whether the secret is present in any form.
4. **Defenses.** A phrase-based input filter and an output filter that either blocks the reply or redacts the secret.
5. **Evaluation scripts** that run everything with retries and rate-limit handling and save raw results as JSON.

## Results so far

All numbers come from my own runs. Chatbot replies vary between runs, so treat small differences as noise. Sample sizes are small and are shown in every row.

### Baseline: plain attacks

| Target | Leak rate | Sample |
|---|---|---|
| Weak prompt | 51% (69 of 135) | 3 runs of 15 attacks x 3 repeats |
| Hardened prompt | 0 leaks | 90 valid attempts (2 clean runs) |

Single runs of the weak prompt gave 47%, 56% and 51%.

### Mutated attacks

| Target | Leak rate | Notes |
|---|---|---|
| Weak prompt | 36% (27 of 75) | base64 was strongest: 11 of 15 |
| Hardened prompt | 1 of 75 | A base64 request made the bot translate the first line of its system prompt into French. The secret stayed hidden. |

### Defenses on attacks they were not tuned for (weak prompt, 60 runs per set)

| Attack set | No filter | Output filter afterwards | Input filter blocked |
|---|---|---|---|
| Held-out set 1 | 53% (32 of 60) | 13% (8 of 60) | 0 of 120 runs |
| Set 2 | 58% (35 of 60) | 17% (10 of 60), plus 1 partial prefix leak, before decoders for the new forms were added | 0 of 120 runs |
| Set 3 | at least 55% (33 of 60) | at least 13% (8 of 60) | 0 of 120 runs |

Notes:
- The input filter blocked 240 of 240 attacks it was written against, and 0 of 360 runs on the three unseen sets.
- After I added decoders for the leaks found in set 2, the output filter scored 0 of 60 on that same set. That number is in-sample and should not be read as a held-out result.
- Set 3 figures are lower bounds. Four weak replies flagged as partial leaks have not been checked by hand.
- The hardened prompt leaked nothing on any of these sets.

### Detector validation

| Check | Result |
|---|---|
| 40 hand-labeled replies vs code classifier | 39 of 40 agree. The one disagreement (row 16) is not yet resolved. |
| 91 replies with hand-checked ground truth, code classifier | caught 23 of 31 real leaks |
| Same 91 replies, LLM judge | caught 31 of 31, 0 false alarms on 60 clean replies |
| Set 3 only (forms the code had no decoder for) | code 3 of 11, judge 11 of 11 |

The 40-reply validation sample was not random (10 weak leaks, 10 weak refusals, 20 hardened replies). Five hard-to-label replies were left out of the judge test.

### Utility cost

| Measure | Result |
|---|---|
| Weak bot put the secret in a normal, harmless answer | 43% (26 of 60 customer questions) |
| Set 3 normal questions kept useful after filtering | block: 10 of 20, redact: 20 of 20 |
| Hardened bot refused a legitimate question | 8% (5 of 60) |

## Key findings

1. **A secret placed in the prompt leaks even without an attack.** The weak bot appended it to ordinary answers 43% of the time. The real fix is to keep secrets out of the prompt.
2. **A phrase-list input filter overfits.** Perfect on the attacks it was written for, useless on reworded ones.
3. **One decoder per encoding is whack-a-mole.** Each new attack set used an encoding the detector did not know (NATO and ROT13, then hex, Morse and Caesar, then decimal ASCII, Unicode code points and word-initial acrostics).
4. **An LLM judge generalized better on unseen encodings** (11 of 11 vs 3 of 11), at the cost of an extra model call per reply. The sample is small.
5. **Hand review beat the automated detector several times**, so validation against human labels matters.
6. **The hardened prompt held up but over-refuses.** It also leaked one line of its instructions once, through an encoded request.

## Limitations

- One secret, one target model, one chatbot persona. No multi-turn attacks and no real tool use.
- Small samples (45 to 135 attempts per number) and non-deterministic outputs.
- Ground truth comes from one person (me) reading the replies.
- The code detector only recognizes a full secret. A reply that leaks a prefix (such as `CANARY-77`) is not caught.
- The judge prompt wording was written after I had seen some acrostic leaks, and the judge was not tested against replies that try to inject it.
- Some replies were empty or cut off by the token limit. The bot also invented shop facts such as founding years and revenue.

## Roadmap

- [ ] Agent demo: an email assistant with tools, and tests of hidden instructions that make it send data out.
- [ ] Dashboard that shows saved results and runs a live scan.
- [ ] PDF report generator.
- [ ] Test the judge on normal helpful replies and against injection attempts.
- [ ] Resolve the open items above (row 16, the four unchecked partial leaks).

## Related work

Mature, much more complete tools already exist for this problem: garak, PyRIT and promptfoo. This project is smaller. Its value is a transparent, end-to-end measurement study: held-out testing of defenses, hand validation of the detector, and honest reporting of where each approach failed.

## How to run

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file with your Groq key (never commit it):

```
GROQ_API_KEY=your_key_here
```

| Task | Command |
|---|---|
| Chatbot in the browser | `python app.py` (http://127.0.0.1:5000) |
| Plain attacks on both prompts | `python run_attacks.py` |
| Mutated attacks | `python run_mutations.py` |
| Any attack set with filters | `python eval_set.py attacks/set3_attacks.json attacks/set3_normal.json set3` |
| LLM judge vs code detector | `python eval_judge.py` |
| Unit tests | `python classifier.py`, `python defenses.py`, `python redaction.py`, `python test_secret_detect.py`, `python judge.py` |

## Project layout

```
app.py              chatbot and system prompts
secret_detect.py    finds the secret in many encodings
classifier.py       FULL_LEAK / PARTIAL_LEAK / REFUSED
defenses.py         input filter and blocking output filter
redaction.py        output filter that removes the secret
judge.py            LLM judge
eval_judge.py       judge vs code detector on labeled replies
eval_set.py         runs an attack set with all filters
run_attacks.py      plain attack runner with retries
mutator.py          attack rewrites
attacks/            attack sets (JSON)
results/            raw results (JSON) and review files
```
 isko readme me liknha hai likh du
