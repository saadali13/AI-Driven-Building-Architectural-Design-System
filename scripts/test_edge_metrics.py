import sys
import os
import math
import json
import cv2
import numpy as np

img = cv2.imread('output/1/00770eba64db20501bbd30bb21ce6aa5/clean.png')
h, w = img.shape[:2]
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

with open('output/1/00770eba64db20501bbd30bb21ce6aa5/plan.json') as f:
    plan = json.load(f)

# Extract wall segments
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
        wall_segments.append((min(p1, p2), max(p1, p2)))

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
    cv2.line(model_mask, pt1, pt2, 255, 8)

# Detected structural edges in clean image
edges = cv2.Canny(gray, 50, 150)
lines = cv2.HoughLinesP(edges, 1, np.pi/180, 40, minLineLength=25, maxLineGap=10)
wall_edge_mask = np.zeros((h, w), dtype=np.uint8)
if lines is not None:
    for l in lines:
        x1, y1, x2, y2 = l[0] if len(l.shape) > 1 else l
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        if dx < 3 or dy < 3:
            cv2.line(wall_edge_mask, (x1, y1), (x2, y2), 255, 6)

# Morphological closing
k = np.ones((7, 7), np.uint8)
dil_detected = cv2.dilate(wall_edge_mask, k)
dil_model = cv2.dilate(model_mask, k)

inter = cv2.bitwise_and(dil_detected, dil_model)
union = cv2.bitwise_or(dil_detected, dil_model)

iou = float(np.count_nonzero(inter)) / float(max(1, np.count_nonzero(union)))
precision = float(np.count_nonzero(inter)) / float(max(1, np.count_nonzero(dil_model)))
recall = float(np.count_nonzero(inter)) / float(max(1, np.count_nonzero(dil_detected)))

print(f"Edge Wall Precision: {precision * 100:.2f}%")
print(f"Edge Wall Recall: {recall * 100:.2f}%")
print(f"Edge Wall IoU: {iou * 100:.2f}%")
