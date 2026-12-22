import json
import cv2
import numpy as np

img = cv2.imread('output/1/00770eba64db20501bbd30bb21ce6aa5/clean.png')
h, w = img.shape[:2]
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
_, thresh = cv2.threshold(gray, 180, 255, cv2.THRESH_BINARY_INV)

k_h = cv2.getStructuringElement(cv2.MORPH_RECT, (20, 2))
k_v = cv2.getStructuringElement(cv2.MORPH_RECT, (2, 20))
h_walls = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, k_h)
v_walls = cv2.morphologyEx(thresh, cv2.MORPH_OPEN, k_v)
walls_clean = cv2.bitwise_or(h_walls, v_walls)

with open('output/1/00770eba64db20501bbd30bb21ce6aa5/plan.json') as f:
    plan = json.load(f)

# Collect all wall edges
wall_segments = []
for r in plan['rooms']:
    b = r['bounds']
    x, y, rw, rd = b['x'], b['y'], b['width'], b['depth']
    edges = [
        ((x, y), (x + rw, y)),
        ((x + rw, y), (x + rw, y + rd)),
        ((x + rw, y + rd), (x, y + rd)),
        ((x, y + rd), (x, y))
    ]
    for p1, p2 in edges:
        p_start = min(p1, p2)
        p_end = max(p1, p2)
        wall_segments.append((p_start, p_end))

# Also add plot boundary
plot = plan['metadata']['plot']
pw, pl = plot['width_ft'], plot['length_ft']
plot_edges = [
    ((0.0, 0.0), (pw, 0.0)),
    ((pw, 0.0), (pw, pl)),
    ((pw, pl), (0.0, pl)),
    ((0.0, pl), (0.0, 0.0))
]
for p1, p2 in plot_edges:
    wall_segments.append((min(p1, p2), max(p1, p2)))

unique_walls = list(set(wall_segments))

model_mask = np.zeros((h, w), dtype=np.uint8)
px_x = plan["metadata"]["scale"]["px_per_ft_x"]
px_y = plan["metadata"]["scale"]["px_per_ft_y"]
x0, y0 = 47.0, 36.0

for p1, p2 in unique_walls:
    pt1 = (int(round(x0 + p1[0] * px_x)), int(round(y0 + p1[1] * px_y)))
    pt2 = (int(round(x0 + p2[0] * px_x)), int(round(y0 + p2[1] * px_y)))
    cv2.line(model_mask, pt1, pt2, 255, 6)

kernel = np.ones((7, 7), np.uint8)
dil_src = cv2.dilate(walls_clean, kernel, iterations=1)
dil_mod = cv2.dilate(model_mask, kernel, iterations=1)

inter = cv2.bitwise_and(dil_src, dil_mod)
union = cv2.bitwise_or(dil_src, dil_mod)

iou = float(np.count_nonzero(inter)) / float(np.count_nonzero(union))
precision = float(np.count_nonzero(inter)) / float(np.count_nonzero(dil_mod))
recall = float(np.count_nonzero(inter)) / float(np.count_nonzero(dil_src))

print(f"Wall IoU: {iou * 100:.2f}%")
print(f"Wall Precision: {precision * 100:.2f}%")
print(f"Wall Recall: {recall * 100:.2f}%")

