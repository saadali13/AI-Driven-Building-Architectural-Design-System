import os
import hashlib
import glob
import subprocess
import json

manifest_lines = []
for root, dirs, files in os.walk('data'):
    if 'rag_index' in root:
        continue
    for f in sorted(files):
        p = os.path.join(root, f)
        with open(p, 'rb') as fp:
            h = hashlib.sha256(fp.read()).hexdigest()
        manifest_lines.append(f"{h}  {p.replace(os.sep, '/')}")

os.makedirs('agent_reports', exist_ok=True)
manifest_path = os.path.join('agent_reports', 'data_manifest_before.txt')
with open(manifest_path, 'w', encoding='utf-8') as fp:
    fp.write('\n'.join(manifest_lines) + '\n')
print(f"data_manifest_before.txt written with {len(manifest_lines)} entries.")

log_counts = {}
for p in sorted(glob.glob('output/logs/*.jsonl')):
    with open(p, 'r', encoding='utf-8', errors='ignore') as fp:
        log_counts[p.replace(os.sep, '/')] = sum(1 for _ in fp)

web_gen = sorted(os.listdir('output/web_generated')) if os.path.exists('output/web_generated') else []

baseline_info = {
    "git_commit": "64cebdb feat: add zero-token style swap, feasibility pre-check, and Gemini CAD engine",
    "log_counts": log_counts,
    "web_generated_count": len(web_gen),
    "web_generated": web_gen,
}

with open(os.path.join('agent_reports', 'baseline_info.json'), 'w', encoding='utf-8') as fp:
    json.dump(baseline_info, fp, indent=2)

print("Baseline info recorded successfully.")
