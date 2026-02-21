import os

import os
import sys
import ctypes
from ctypes.util import find_library

def load_zbar():
    # Attempt to find the library using ctypes
    lib_path = find_library('zbar')
    if not lib_path:
        # Check common brewing locations on Apple Silicon
        potential_paths = [
            './libzbar.dylib',
            '/opt/homebrew/lib/libzbar.dylib',
            '/usr/local/lib/libzbar.dylib',
        ]
        for path in potential_paths:
            if os.path.exists(path):
                lib_path = path
                break
    
    if lib_path:
        try:
            ctypes.cdll.LoadLibrary(lib_path)
        except OSError:
            pass

load_zbar()

import cv2
from pyzbar.pyzbar import decode
import matplotlib.pyplot as plt
import numpy as np


input_dir = './data'

for j in sorted(os.listdir(input_dir)):
    img = cv2.imread(os.path.join(input_dir, j))

    qr_info = decode(img)

    for qr in qr_info:

        data = qr.data
        rect = qr.rect
        polygon = qr.polygon

        print(data)
        print(rect)
        print(polygon)

        img = cv2.rectangle(img, (rect.left, rect.top), (rect.left + rect.width, rect.top + rect.height),
                            (0, 255, 0), 5)

        img = cv2.polylines(img, [np.array(polygon)], True, (255, 0, 0), 5)

        plt.imshow(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        plt.show()