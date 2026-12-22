import os
import csv
import cv2

subfolders = ['1', '3', '5', '7', '10']
output_csv = os.path.join('output', 'inventory.csv')
os.makedirs('output', exist_ok=True)

rows = []
for sub in subfolders:
    if not os.path.exists(sub):
        continue
    files = sorted(os.listdir(sub))
    for f in files:
        if not f.lower().endswith(('.png', '.jpg', '.jpeg', '.webp', '.pdf')):
            continue
        filepath = os.path.join(sub, f)
        w, h = 0, 0
        notes = ''
        floors = '1'
        try:
            img = cv2.imread(filepath)
            if img is not None:
                h, w = img.shape[:2]
                aspect = w / h if h > 0 else 1.0
                if aspect > 1.4:
                    floors = 'multi_floor_candidate'
                    notes = f'Wide aspect ratio ({aspect:.2f}), likely paired ground/first floor'
                else:
                    notes = f'Standard aspect ratio ({aspect:.2f})'
            else:
                notes = 'Unable to decode raster image'
        except Exception as e:
            notes = f'Error: {str(e)}'
        
        rows.append({
            'subfolder': sub,
            'filename': f,
            'width_px': w,
            'height_px': h,
            'floors_detected': floors,
            'notes': notes
        })

with open(output_csv, 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=['subfolder', 'filename', 'width_px', 'height_px', 'floors_detected', 'notes'])
    writer.writeheader()
    writer.writerows(rows)

print(f'Inventory written to {output_csv} with {len(rows)} entries.')

