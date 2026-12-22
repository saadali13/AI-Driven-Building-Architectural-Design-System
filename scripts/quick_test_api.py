import urllib.request
import json

req = urllib.request.Request(
    'http://127.0.0.1:8000/api/generate',
    data=json.dumps({"prompt": "10 Marla house in Lahore"}).encode('utf-8'),
    headers={'Content-Type': 'application/json'}
)
try:
    with urllib.request.urlopen(req) as r:
        print("SUCCESS:", r.status, r.read()[:200])
except urllib.error.HTTPError as e:
    print("HTTP ERROR:", e.code, e.read().decode())
