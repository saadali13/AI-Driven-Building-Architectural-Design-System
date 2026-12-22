import cv2
import numpy as np

img = cv2.imread('1/00770eba64db20501bbd30bb21ce6aa5.jpg')
gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
h, w = gray.shape

# Threshold dark lines
_, bin_inv = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY_INV)

# Find outer rectangular boundary of plot
# Check rows for horizontal boundary lines near top (0-60) and bottom (1500-1584)
top_profile = np.sum(bin_inv[:80, :], axis=1)
bottom_profile = np.sum(bin_inv[1500:, :], axis=1)

y_top = np.argmax(top_profile)
y_bottom = 1500 + np.argmax(bottom_profile)

left_profile = np.sum(bin_inv[:, :80], axis=0)
right_profile = np.sum(bin_inv[:, 800:], axis=0)

x_left = np.argmax(left_profile)
x_right = 800 + np.argmax(right_profile)

print(f"Detected outer plot border:")
print(f"X: {x_left} to {x_right} (width = {x_right - x_left} px)")
print(f"Y: {y_top} to {y_bottom} (height = {y_bottom - y_top} px)")
print(f"Scale X (for 50ft): {(x_right - x_left) / 50.0:.3f} px/ft")
print(f"Scale Y (for 90ft): {(y_bottom - y_top) / 90.0:.3f} px/ft")

