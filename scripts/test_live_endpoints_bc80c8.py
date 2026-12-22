import urllib.request
import urllib.parse
import json
import os

PROJECT_ID = "archi_35x65_traditiona_bc80c8"
OUT_DIR = "output/preview/recipes"
os.makedirs(OUT_DIR, exist_ok=True)

# 1. Test Modern Box Frame GET elevation
url_elev_modern = f"http://127.0.0.1:8000/api/elevation?project_id={PROJECT_ID}&style=modern&sub_style=box_frame"
print("Calling:", url_elev_modern)
req = urllib.request.Request(url_elev_modern)
with urllib.request.urlopen(req) as resp:
    data = resp.read()
    path_modern_elev = os.path.join(OUT_DIR, "live_bc80c8_modern_box_frame_elevation.png")
    with open(path_modern_elev, "wb") as f:
        f.write(data)
    print(f"Saved Modern Box Frame Elevation: {path_modern_elev} ({len(data)} bytes)")

# 2. Test Modern Box Frame POST /api/design/style
post_data = json.dumps({
    "project_id": PROJECT_ID,
    "style": "modern",
    "sub_style": "box_frame"
}).encode("utf-8")
req_post = urllib.request.Request("http://127.0.0.1:8000/api/design/style", data=post_data, headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req_post) as resp:
    res_json = json.loads(resp.read().decode("utf-8"))
    print("Modern Box Frame Style Swap Response:")
    print("  success:", res_json.get("success"))
    print("  style:", res_json.get("style"))
    print("  sub_style:", res_json.get("sub_style"))
    print("  three_d_nodes count:", len(res_json.get("three_d_model", {}).get("nodes", [])))
    print("  first 3 nodes:", [n["name"] for n in res_json.get("three_d_model", {}).get("nodes", [])[:3]])

# 3. Test Spanish Revival Villa GET elevation
url_elev_spanish = f"http://127.0.0.1:8000/api/elevation?project_id={PROJECT_ID}&style=spanish&sub_style=revival_villa"
print("\nCalling:", url_elev_spanish)
req = urllib.request.Request(url_elev_spanish)
with urllib.request.urlopen(req) as resp:
    data = resp.read()
    path_spanish_elev = os.path.join(OUT_DIR, "live_bc80c8_spanish_revival_villa_elevation.png")
    with open(path_spanish_elev, "wb") as f:
        f.write(data)
    print(f"Saved Spanish Revival Villa Elevation: {path_spanish_elev} ({len(data)} bytes)")

# 4. Test Spanish Revival Villa POST /api/design/style
post_data_spanish = json.dumps({
    "project_id": PROJECT_ID,
    "style": "spanish",
    "sub_style": "revival_villa"
}).encode("utf-8")
req_post_sp = urllib.request.Request("http://127.0.0.1:8000/api/design/style", data=post_data_spanish, headers={"Content-Type": "application/json"})
with urllib.request.urlopen(req_post_sp) as resp:
    res_json_sp = json.loads(resp.read().decode("utf-8"))
    print("Spanish Revival Villa Style Swap Response:")
    print("  success:", res_json_sp.get("success"))
    print("  style:", res_json_sp.get("style"))
    print("  sub_style:", res_json_sp.get("sub_style"))
    print("  three_d_nodes count:", len(res_json_sp.get("three_d_model", {}).get("nodes", [])))
    print("  first 3 nodes:", [n["name"] for n in res_json_sp.get("three_d_model", {}).get("nodes", [])[:3]])
