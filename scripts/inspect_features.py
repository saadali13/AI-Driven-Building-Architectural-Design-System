import cv2
import numpy as np

img = cv2.imread('1/00770eba64db20501bbd30bb21ce6aa5.jpg')
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

# Check the stair lobby region: Y: [825, 1029], X: [134, 447]
stair_roi = gray[825:1029, 134:447]
print("Stair ROI min/max:", np.min(stair_roi), np.max(stair_roi))

# Find lines inside stair ROI to count risers/treads
edges_stair = cv2.Canny(stair_roi, 50, 150)
lines_stair = cv2.HoughLinesP(edges_stair, 1, np.pi/180, 40, minLineLength=30, maxLineGap=5)
print(f"Stair lines found: {len(lines_stair) if lines_stair is not None else 0}")

# Check door arcs / fenestration in the plan
# Find circular arcs or 45-degree lines that indicate door swings
circles = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, dp=1.2, minDist=30, param1=50, param2=30, minRadius=15, maxRadius=60)
print(f"Hough circles (potential door arcs): {len(circles[0]) if circles is not None else 0}")

