import requests
import json

queries = [
    "What breaks if I change authenticate_user()?",
    "Which tests should I run after modifying this function?",
    "Which files most frequently change together with this file?",
    "Who has modified this module the most?",
    "Show me the dependency chain between this function and the database layer."
]

url = "http://127.0.0.1:8000/api/query"

print("--- RUNNING PRD §7 EXAMPLE QUERIES AUDIT ---")
for i, q in enumerate(queries, 1):
    print(f"\nQuery {i}: \"{q}\"")
    payload = {"question": q}
    try:
        res = requests.post(url, json=payload)
        if res.status_code == 200:
            print(json.dumps(res.json(), indent=2))
        else:
            print(f"FAILED (Status {res.status_code}): {res.text}")
    except Exception as e:
        print(f"ERROR: {e}")
