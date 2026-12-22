import cv2
import json
import numpy as np

img = cv2.imread('1/00770eba64db20501bbd30bb21ce6aa5.jpg')
h, w = img.shape[:2]
print(f"Image shape: {w}x{h}")

with open('dataset/gemini_extracted/1_00770eba64db20501bbd30bb21ce6aa5_dataset.json', 'r', encoding='utf-8') as f:
    d = json.load(f)

print(f"Title: {d.get('project_title')}")
print(f"Plot dimensions: {d.get('dimensions_overall')}")
print("\nRooms:")
for r in d['rooms']:
    box = r['box_2d']
    ymin = int(box[0] * h / 1000.0)
    xmin = int(box[1] * w / 1000.0)
    ymax = int(box[2] * h / 1000.0)
    xmax = int(box[3] * w / 1000.0)
    dy = ymax - ymin
    dx = xmax - xmin
    print(f"{r['name']:22s} | Raw: {r['dimensions_raw']:15s} | Y: [{ymin:4d}, {ymax:4d}] (h={dy:3d}) | X: [{xmin:4d}, {xmax:4d}] (w={dx:3d})")

