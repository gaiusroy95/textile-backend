"""Perspective normalization for flat fabric regions."""

import cv2
import numpy as np


def find_largest_quad(mask: np.ndarray) -> np.ndarray | None:
    """Find the four corners of the largest contour in a binary mask."""
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    largest = max(contours, key=cv2.contourArea)
    peri = cv2.arcLength(largest, True)
    approx = cv2.approxPolyDP(largest, 0.02 * peri, True)

    if len(approx) == 4:
        return approx.reshape(4, 2).astype(np.float32)

    rect = cv2.minAreaRect(largest)
    box = cv2.boxPoints(rect)
    return np.array(box, dtype=np.float32)


def order_points(pts: np.ndarray) -> np.ndarray:
    """Order corners: top-left, top-right, bottom-right, bottom-left."""
    rect = np.zeros((4, 2), dtype=np.float32)
    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)]
    rect[3] = pts[np.argmax(diff)]
    return rect


def warp_perspective(bgr: np.ndarray, corners: np.ndarray, size: int = 512) -> np.ndarray:
    """Apply perspective transform to flatten a quadrilateral region."""
    ordered = order_points(corners)
    dst = np.array(
        [[0, 0], [size - 1, 0], [size - 1, size - 1], [0, size - 1]],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(ordered, dst)
    return cv2.warpPerspective(bgr, matrix, (size, size), flags=cv2.INTER_LINEAR)


def normalize_fabric_region(bgr: np.ndarray, alpha_mask: np.ndarray | None = None) -> np.ndarray:
    """
    Attempt perspective correction on the fabric mask.
    Falls back to center crop if no quadrilateral is found.
    """
    h, w = bgr.shape[:2]
    if alpha_mask is not None:
        mask = (alpha_mask > 128).astype(np.uint8) * 255
    else:
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        _, mask = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)

    corners = find_largest_quad(mask)
    if corners is not None:
        try:
            return warp_perspective(bgr, corners, size=min(h, w, 768))
        except cv2.error:
            pass

    # Fallback: tight bounding box crop
    ys, xs = np.where(mask > 0)
    if len(xs) == 0:
        return bgr
    x1, x2 = xs.min(), xs.max()
    y1, y2 = ys.min(), ys.max()
    crop = bgr[y1:y2, x1:x2]
    side = min(crop.shape[0], crop.shape[1])
    cy, cx = crop.shape[0] // 2, crop.shape[1] // 2
    half = side // 2
    return crop[cy - half : cy + half, cx - half : cx + half]
