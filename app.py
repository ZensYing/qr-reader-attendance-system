import os
import time
import cv2
import sys
import ctypes
from ctypes.util import find_library
from pyzbar.pyzbar import decode
from flask import Flask, render_template, request, redirect, url_for, send_file, Response, session, flash
import qrcode
from datetime import datetime
import pytz
import pyotp
from functools import wraps

import threading
import asyncio
from prisma import Prisma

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

app = Flask(__name__)
app.secret_key = 'super_secret_attendance_key_123'
QR_CODE_DIR = "static/qrcodes"
PROFILE_PIC_DIR = "static/profiles"

# --- LOGIN DECORATOR ---
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    return decorated_function
# -----------------------

# --- PRISMA SYNC WRAPPER SETUP ---
# Create a dedicated event loop in a background thread for Prisma to run correctly
prisma_loop = asyncio.new_event_loop()
def run_prisma_loop():
    asyncio.set_event_loop(prisma_loop)
    prisma_loop.run_forever()

threading.Thread(target=run_prisma_loop, daemon=True).start()

db = Prisma()
asyncio.run_coroutine_threadsafe(db.connect(), prisma_loop).result()

def run_sync(coro):
    """Utility to run Prisma async ops from the Flask sync environment."""
    return asyncio.run_coroutine_threadsafe(coro, prisma_loop).result()
# ---------------------------------

# Global Camera Variable
camera = None

# Timezone Configuration
TZ_KH = pytz.timezone('Asia/Phnom_Penh')

def get_kh_time():
    return datetime.now(TZ_KH)

def init_db():
    """Seed the database with default roles if none exist."""
    role_count = run_sync(db.role.count())
    if role_count == 0:
        run_sync(db.role.create(data={"name": "Admin", "permissions": "dashboard,logs,scanner,roles"}))
        run_sync(db.role.create(data={"name": "Manager", "permissions": "dashboard,logs,scanner"}))
        run_sync(db.role.create(data={"name": "Employee", "permissions": "scanner"}))
        print("Prisma: Database initialized with default roles.")
        
        # Optionally create a default super admin
        secret = pyotp.random_base32()
        run_sync(db.user.create(data={
            "name": "Super Admin",
            "role_id": 1,
            "otp_secret": secret
        }))
        print(f"Default admin created. ID: 1, OTP Secret: {secret}")

@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        email = request.form.get('email')
        otp_code = request.form.get('otp_code')
        
        user = run_sync(db.user.find_first(where={"email": email}, include={"role": True}))
        if user:
            # Bypass for fixed admin user
            if user.email == "thakhmer855@gmail.com" and otp_code == "1511":
                session['user_id'] = user.id
                session['user_name'] = user.name
                session['role_name'] = user.role.name if user.role else 'Employee'
                session['permissions'] = user.role.permissions if user.role else ''
                return redirect(url_for('index'))
                
            # Standard OTP verification
            if user.otp_secret:
                totp = pyotp.TOTP(user.otp_secret)
                if totp.verify(otp_code):
                    session['user_id'] = user.id
                    session['user_name'] = user.name
                    session['role_name'] = user.role.name if user.role else 'Employee'
                    session['permissions'] = user.role.permissions if user.role else ''
                    return redirect(url_for('index'))
                else:
                    flash('Invalid OTP Code. Please verify with admin.', 'error')
            else:
                flash('User not found or no OTP setup.', 'error')
        else:
            flash('User not found.', 'error')
            
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))

@app.route('/')
@login_required
def index():
    if 'dashboard' not in session.get('permissions', ''):
        return render_template('employee_dashboard.html')
        
    users_raw = run_sync(db.user.find_many(include={"role": True}, order={"id": "desc"}))
    users = []
    for u in users_raw:
        # Generate current OTP for admin to see
        current_otp = "N/A"
        if u.email == "thakhmer855@gmail.com":
            current_otp = "1511"
        elif u.otp_secret:
            current_otp = pyotp.TOTP(u.otp_secret).now()
            
        users.append((
            u.id, 
            u.name, 
            u.role.name if u.role else "None", 
            u.start_time, 
            u.end_time, 
            u.email, 
            u.phone, 
            u.profile_pic,
            current_otp
        ))
    
    roles_raw = run_sync(db.role.find_many(order={"name": "asc"}))
    roles = [(r.id, r.name) for r in roles_raw]
        
    return render_template('index.html', users=users, roles=roles)

@app.route('/api/otps')
@login_required
def api_otps():
    if 'dashboard' not in session.get('permissions', ''):
        return {"error": "Unauthorized"}, 403
    
    users_raw = run_sync(db.user.find_many())
    otps = {}
    for u in users_raw:
        if u.email == "thakhmer855@gmail.com":
            otps[u.id] = "1511"
        elif u.otp_secret:
            otps[u.id] = pyotp.TOTP(u.otp_secret).now()
        else:
            otps[u.id] = "N/A"
    return otps

@app.route('/add_user', methods=['POST'])
def add_user():
    name = request.form.get('name')
    email = request.form.get('email')
    phone = request.form.get('phone')
    role_id = request.form.get('role_id')
    start_time = request.form.get('start_time')
    end_time = request.form.get('end_time')
    
    # Handle Profile Picture Upload
    profile_pic = request.files.get('profile_pic')
    pic_filename = None
    if profile_pic and profile_pic.filename != '':
        from werkzeug.utils import secure_filename
        ext = secure_filename(profile_pic.filename).rsplit('.', 1)[-1]
        pic_filename = f"{int(time.time())}.{ext}"
        profile_pic.save(os.path.join(PROFILE_PIC_DIR, pic_filename))
    
    if name and role_id:
        otp_secret = pyotp.random_base32()
        user = run_sync(db.user.create(data={
            "name": name,
            "email": email,
            "phone": phone,
            "profile_pic": pic_filename,
            "role_id": int(role_id),
            "start_time": start_time,
            "end_time": end_time,
            "otp_secret": otp_secret
        }))
        
        # Generate QR Code
        qr_content = str(user.id)
        qr = qrcode.make(qr_content)
        qr_path = os.path.join(QR_CODE_DIR, f"{user.id}.png")
        qr.save(qr_path)
            
    return redirect(url_for('index'))

@app.route('/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    # First delete logs referencing this user to satisfy foreign key constraints
    run_sync(db.log.delete_many(where={'user_id': user_id}))
    
    # Next find the user to delete any stored files
    user = run_sync(db.user.find_unique(where={'id': user_id}))
    if user:
        if user.profile_pic:
            pic_path = os.path.join(PROFILE_PIC_DIR, user.profile_pic)
            if os.path.exists(pic_path):
                try: os.remove(pic_path)
                except OSError: pass
                
        qr_path = os.path.join(QR_CODE_DIR, f"{user.id}.png")
        if os.path.exists(qr_path):
            try: os.remove(qr_path)
            except OSError: pass
            
        run_sync(db.user.delete(where={'id': user_id}))
        
    return redirect(url_for('index'))

@app.route('/edit_user', methods=['POST'])
def edit_user():
    user_id = int(request.form.get('user_id'))
    name = request.form.get('name')
    email = request.form.get('email')
    phone = request.form.get('phone')
    role_id = request.form.get('role_id')
    start_time = request.form.get('start_time')
    end_time = request.form.get('end_time')
    
    # Handle Profile Picture Upload
    profile_pic = request.files.get('profile_pic')
    pic_filename = None
    if profile_pic and profile_pic.filename != '':
        from werkzeug.utils import secure_filename
        ext = secure_filename(profile_pic.filename).rsplit('.', 1)[-1]
        pic_filename = f"{int(time.time())}.{ext}"
        profile_pic.save(os.path.join(PROFILE_PIC_DIR, pic_filename))
        
    if name and role_id:
        update_data = {
            "name": name,
            "email": email,
            "phone": phone,
            "role_id": int(role_id),
            "start_time": start_time,
            "end_time": end_time
        }
        
        if pic_filename:
            # Optionally delete old pic here, but we'll just overwrite in DB for now
            update_data["profile_pic"] = pic_filename
            
        run_sync(db.user.update(
            where={'id': user_id},
            data=update_data
        ))
        
    return redirect(url_for('index'))

@app.route('/roles')
@login_required
def roles_page():
    if 'roles' not in session.get('permissions', ''):
        return redirect(url_for('index'))
    roles_raw = run_sync(db.role.find_many(order={"id": "asc"}))
    roles = [(r.id, r.name, r.permissions) for r in roles_raw]
    return render_template('roles.html', roles=roles)

@app.route('/add_role', methods=['POST'])
@login_required
def add_role():
    if 'roles' not in session.get('permissions', ''):
        return redirect(url_for('index'))
    
    name = request.form.get('name')
    # Get multiple permissions as a list
    permissions = request.form.getlist('permissions')
    
    if name and permissions:
        permissions_str = ",".join(permissions)
        try:
            run_sync(db.role.create(data={
                "name": name,
                "permissions": permissions_str
            }))
        except Exception as e:
            print("Role creation failed (maybe duplicate):", e)
            pass

    return redirect(url_for('roles_page'))

@app.route('/logs')
@login_required
def view_logs():
    if 'logs' not in session.get('permissions', ''):
        return redirect(url_for('index'))
        
    logs_raw = run_sync(db.log.find_many(include={"user": {"include": {"role": True}}}, order={"timestamp": "desc"}))
    logs = []
    for l in logs_raw:
        # Convert UTC to local if needed, but Prisma uses timezone-aware or naive datetimes.
        ts = l.timestamp.strftime("%Y-%m-%d %H:%M:%S") if l.timestamp else "Unknown Time"
        u_name = l.user.name if l.user else "Unknown User"
        r_name = l.user.role.name if (l.user and l.user.role) else "Unknown"
        logs.append((ts, u_name, r_name, l.type))

    return render_template('logs.html', logs=logs)

@app.route('/download_qr/<user_id>')
def download_qr(user_id):
    path = os.path.join(QR_CODE_DIR, f"{user_id}.png")
    if os.path.exists(path):
        return send_file(path, as_attachment=True)
    return "QR Code not found", 404

def get_camera():
    global camera
    if camera is None:
        camera = cv2.VideoCapture(0)
    return camera

def gen_frames(mode):
    cam = get_camera()
    last_scan_time = {}
    SCAN_COOLDOWN = 3

    while True:
        try:
            success, frame = cam.read()
            if not success:
                break
            
            # Draw Mode Indicator
            cv2.putText(frame, f"MODE: {mode.upper()}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 0), 2)
            
            qr_info = decode(frame)
            for qr in qr_info:
                data = qr.data.decode('utf-8')
                rect = qr.rect
                
                try:
                    user_id_int = int(data)
                except ValueError:
                    user_id_int = -1
                
                user = run_sync(db.user.find_first(where={"id": user_id_int}, include={"role": True}))
                
                color = (0, 0, 255) # Red (Error/Unknown)
                msg = "UNKNOWN"
                status_msg = ""

                if user:
                    msg = user.name
                    
                    # Logic Checks
                    now_kh = get_kh_time()
                    today_date = now_kh.strftime("%Y-%m-%d")
                    
                    # Check existing logs for today
                    daily_logs = run_sync(db.log.find_many(where={"user_id": user.id, "date": today_date}))
                    
                    has_checkin = any(log.type == 'checkin' for log in daily_logs)
                    has_checkout = any(log.type == 'checkout' for log in daily_logs)
                    
                    can_proceed = False
                    
                    if mode == 'checkin':
                        if has_checkin:
                            status_msg = "ALREADY CHECKED IN"
                            msg = "Please switch to Checkout"
                        else:
                            status_msg = "CHECKING IN..."
                            can_proceed = True
                            color = (0, 255, 0)
                            
                    elif mode == 'checkout':
                        if not has_checkin:
                            status_msg = "NO CHECK IN RECORD"
                            msg = "Must Check In First"
                        elif has_checkout:
                            status_msg = "ALREADY CHECKED OUT"
                            msg = "Done for today"
                        else:
                            status_msg = "CHECKING OUT..."
                            can_proceed = True
                            color = (0, 255, 0)

                    # Processing the Action (with cooldown)
                    current_time = time.time()
                    if can_proceed:
                        if data not in last_scan_time or (current_time - last_scan_time[data] > SCAN_COOLDOWN):
                            last_scan_time[data] = current_time
                            
                            # Log to DB
                            # Convert naive dates slightly if needed, but Prisma will accept naive or aware.
                            # Just giving Prisma a datetime object is best:
                            run_sync(db.log.create(data={
                                "user_id": user.id,
                                "type": mode,
                                "timestamp": now_kh,
                                "date": today_date
                            }))
                            
                            status_msg = "SUCCESS"
                        else:
                            status_msg = "WAIT..." # Cooldown period

                # Draw UI
                # Main Box
                cv2.rectangle(frame, (rect.left, rect.top), (rect.left + rect.width, rect.top + rect.height), color, 4)
                # Name
                cv2.putText(frame, msg, (rect.left, rect.top - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2)
                # Status/Warning
                if status_msg:
                    cv2.putText(frame, status_msg, (rect.left, rect.top + rect.height + 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

            ret, buffer = cv2.imencode('.jpg', frame)
            frame = buffer.tobytes()
            yield (b'--frame\r\n'
                   b'Content-Type: image/jpeg\r\n\r\n' + frame + b'\r\n')
        except Exception as e:
            print(f"Error checking camera frame: {e}")
            pass

@app.route('/scanner')
@login_required
def scanner_page():
    if 'scanner' not in session.get('permissions', ''):
        return redirect(url_for('index'))
    return render_template('scanner.html')

@app.route('/video_feed')
def video_feed():
    mode = request.args.get('mode', 'checkin')
    return Response(gen_frames(mode), mimetype='multipart/x-mixed-replace; boundary=frame')

if __name__ == '__main__':
    if not os.path.exists(QR_CODE_DIR):
        os.makedirs(QR_CODE_DIR)
    if not os.path.exists(PROFILE_PIC_DIR):
        os.makedirs(PROFILE_PIC_DIR)
        
    init_db()
    
    try:
        app.run(debug=True, port=5001, use_reloader=False) # Disable reloader to prevent camera & prisma issues
    finally:
        if camera:
            camera.release()
