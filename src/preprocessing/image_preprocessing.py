"""Các biến thể ảnh để so sánh OCR sau này; chưa chọn biến thể tối ưu."""
import cv2
import numpy as np
from PIL import Image, ImageOps

def variants(image, max_side=1600):
    """PIL RGB image -> dict RGB/grayscale uint8; không sửa ảnh gốc.
    BASELINE giữ nguyên độ phân giải; các biến thể chỉ dùng trong development/test.
    """
    im=ImageOps.exif_transpose(image).convert('RGB')
    original=np.asarray(im).copy()
    resized=im.copy();resized.thumbnail((max_side,max_side),Image.Resampling.LANCZOS)
    gray=cv2.cvtColor(np.asarray(resized),cv2.COLOR_RGB2GRAY)
    enhanced=cv2.createCLAHE(clipLimit=2.0,tileGridSize=(8,8)).apply(gray)
    blurred=cv2.GaussianBlur(enhanced,(3,3),0)
    threshold=cv2.adaptiveThreshold(blurred,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY,31,9)
    return {'original':original,'gray_resize':gray,'clahe':enhanced,'adaptive_threshold':threshold}
