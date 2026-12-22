import os
import glob
import json

data_files = glob.glob("data/**/*.*", recursive=True)
folders = sorted(set(os.path.dirname(f) for f in data_files))

print("=== DATASET INVENTORY ===")
for folder in folders:
    files = glob.glob(os.path.join(folder, "*.*"))
    non_dir = [f for f in files if os.path.isfile(f)]
    total_size = sum(os.path.getsize(f) for f in non_dir)
    print(f"{folder} ({len(non_dir)} files, {total_size/1024:.1f} KB)")
    for f in non_dir[:3]:
        name = os.path.basename(f)
        sz = os.path.getsize(f)
        print(f"   - {name} ({sz} bytes)")
    if len(non_dir) > 3:
        print(f"   ... and {len(non_dir) - 3} more")
