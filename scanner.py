
import os
import time
import sys
import ctypes
from ctypes.util import find_library
import sqlite3
import datetime

# --- LOAD ZBAR LIBRARY (Fix for macOS) ---
def load_zbar():
    lib_path = find_library('zbar')
    if not lib_path:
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
# -----------------------------------------

import cv2
from pyzbar.pyzbar import decode
import numpy as np

# Database Configuration
DB_NAME = "attendance.db"

# Helper to play Mac system sounds
def play_sound(success=True):
    if success:
        os.system("afplay /System/Library/Sounds/Glass.aiff")
    else:
        os.system("afplay /System/Library/Sounds/Basso.aiff")

def get_user_by_id(user_id):
    try:
        with sqlite3.connect(DB_NAME) as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT name, role FROM users WHERE id = ?", (user_id,))
            return cursor.fetchone()
    except:
        return None

def log_attendance(user_id):
    with sqlite3.connect(DB_NAME) as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO logs (user_id) VALUES (?)", (user_id,))
        conn.commit()

# Main Webcam Loop
cap = cv2.VideoCapture(0)
cap.set(3, 1280) # Width
cap.set(4, 720) # Height

# Cooldown to prevent multiple scans of the same person instantly
last_scan_time = {}
SCAN_COOLDOWN = 5 # seconds

print("Starting Scanner... Press 'q' to quit.")

while True:
    success, frame = cap.read()
    if not success:
        break

    qr_info = decode(frame)

    for qr in qr_info:
        data = qr.data.decode('utf-8')
        rect = qr.rect
        polygon = qr.polygon

        # Attempt to find user in DB
        # The QR code contains the ID as a string
        user = get_user_by_id(data)
        
        current_time = time.time()
        
        # Color based on authorization
        color = (0, 0, 255) # Red by default (Denied)
        msg = "UNKNOWN USER"

        if user:
            user_name, user_role = user
            color = (0, 255, 0) # Green (Granted)
            msg = f"{user_name}"

            # Check Cooldown
            if data not in last_scan_time or (current_time - last_scan_time[data] > SCAN_COOLDOWN):
                last_scan_time[data] = current_time
                log_attendance(data)
                play_sound(success=True)
                print(f"✅ Access Granted: {user_name} ({user_role})")
            else:
                # User valid but just scanned (prevent spamming log/sound)
                pass 
        else:
            # Unknown QR Code
            play_sound(success=False)

        # Draw UI
        cv2.rectangle(frame, (rect.left, rect.top), (rect.left + rect.width, rect.top + rect.height), color, 4)
        cv2.putText(frame, msg, (rect.left, rect.top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.9, color, 2)

    cv2.imshow('Attendance Scanner', frame)

    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
