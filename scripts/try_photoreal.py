"""Try the AI visualisation on one finished design (needs GEMINI_API_KEY in .env and internet).
    python scripts/try_photoreal.py <design id> [elevation|3d]
Prints where the picture was saved. Does not print the key."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from generation.photoreal import render_photoreal  # noqa: E402

pid = sys.argv[1]
kind = sys.argv[2] if len(sys.argv) > 2 else "elevation"
d = os.path.join("output", "web_generated", pid)
style = "spanish villa" if "spanish" in pid else "modern"
r = render_photoreal(d, kind, style=style, storeys=2)
print(r)
