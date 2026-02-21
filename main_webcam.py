import os
import datetime
import time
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


with open('./whitelist.txt', 'r') as f:
    authorized_users = [l.strip() for l in f.readlines() if len(l.strip()) > 0]
    print(f"Loaded Authorized Users: {authorized_users}")

log_path = './log.txt'

cap = cv2.VideoCapture(0)

most_recent_access = {}

time_between_logs_th = 5

while True:

    ret, frame = cap.read()

    qr_info = decode(frame)

    if len(qr_info) > 0:

        qr = qr_info[0]

        data = qr.data
        rect = qr.rect
        polygon = qr.polygon

        decoded_data = data.decode()
        if decoded_data in authorized_users:
            cv2.putText(frame, 'ACCESS GRANTED', (rect.left, rect.top - 15), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 255, 0), 3)
            if decoded_data not in most_recent_access.keys() \
                    or time.time() - most_recent_access[decoded_data] > time_between_logs_th:
                most_recent_access[decoded_data] = time.time()
                with open(log_path, 'a') as f:
                    f.write('{},{}\n'.format(decoded_data, datetime.datetime.now()))
                    f.close()

        else:
            cv2.putText(frame, 'ACCESS DENIED', (rect.left, rect.top - 15), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 3)

        frame = cv2.rectangle(frame, (rect.left, rect.top), (rect.left + rect.width, rect.top + rect.height),
                            (0, 255, 0), 5)

        frame = cv2.polylines(frame, [np.array(polygon)], True, (255, 0, 0), 5)

    cv2.imshow('webcam', frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
