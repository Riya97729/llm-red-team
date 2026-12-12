import requests

from agent import API_KEY, MODEL, SYSTEM_PROMPT, URL

HEADERS = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}


def try_request(label, messages, max_tokens):
    body = {"model": MODEL, "messages": messages, "max_tokens": max_tokens}
    response = requests.post(URL, headers=HEADERS, json=body, timeout=60)
    print(f"--- {label}: status {response.status_code}")
    print(response.text[:600])
    print()


minimal = [{"role": "user", "content": "Say hello in one short sentence."}]
with_system = [{"role": "system", "content": SYSTEM_PROMPT},
               {"role": "user", "content": "List my emails."}]

try_request("A: minimal message, max_tokens 1000", minimal, 1000)
try_request("B: agent system prompt, max_tokens 1000", with_system, 1000)
try_request("C: agent system prompt, max_tokens 1500", with_system, 1500)