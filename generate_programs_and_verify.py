#!/usr/bin/env python3
import json

print(json.dumps({
    "ok": False,
    "error": "superseded: use verifier.py with a certificate bundle (see IMPLEMENTATION_PLAN.md)"
}, indent=2, sort_keys=True))
