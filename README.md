# qr-reader-attendance-system

QR reader + attendance system with Python and OpenCV!

[![Watch the video](https://img.youtube.com/vi/5eahBYvDJjA/0.jpg)](https://www.youtube.com/watch?v=5eahBYvDJjA)

## Features

- **Web Dashboard**: Manage users, roles, and schedules cleanly via a browser.
- **Auto QR Generation**: Creates and saves a unique QR code for every new user.
- **Webcam Scanner**: Scan QR codes directly from the browser to log attendance.
- **Check-in / Check-out Logic**: Prevents duplicate scans and tracks daily attendance.
- **Database Backed**: Uses SQLite for reliable data storage.

---

## 🚀 Setup Instructions

Follow these steps to run the project correctly on your machine.

### Prerequisites

Ensure you have **Python 3.9+** installed. You can download it from [python.org](https://www.python.org/).

### 🍎 macOS Setup

**1. Install System Dependencies**
The `pyzbar` library requires the `zbar` shared library on Mac.
Open your terminal and run (requires [Homebrew](https://brew.sh/)):

```bash
brew install zbar
```

**2. Open Terminal & Navigate to Project**

```bash
cd path/to/assignment-qr-reader/qr-reader-attendance-system
```

**3. Create & Activate Virtual Environment**

```bash
python3 -m venv venv
source venv/bin/activate
```

**4. Install Python Requirements**

```bash
pip install -r requirements.txt
pip install flask "qrcode[pil]" pytz
```

_(Note: If you encounter `ImportError: Unable to find zbar shared library` when running the app later, run this command once in your terminal: `export DYLD_LIBRARY_PATH=$(brew --prefix zbar)/lib:$DYLD_LIBRARY_PATH`)_

---

### 🪟 Windows Setup

**1. Open Command Prompt (or PowerShell) & Navigate to Project**

```cmd
cd path\to\assignment-qr-reader\qr-reader-attendance-system
```

**2. Create & Activate Virtual Environment**

```cmd
python -m venv venv
venv\Scripts\activate
```

**3. Install Python Requirements**
On Windows, `zbar` is usually installed automatically with `pyzbar`.

```cmd
pip install -r requirements.txt
pip install flask "qrcode[pil]" pytz
```

_(Note: If you get a 'Microsoft Visual C++ 14.0 or greater is required' error, you will need to install the [Build Tools for Visual Studio](https://visualstudio.microsoft.com/visual-cpp-build-tools/).)_

---

## 🏃‍♂️ How to Run the Application

Once your environment is set up and activated, you can start the system.

**1. Start the Dashboard (User Management & Scanning)**
Run this command to start the Flask server:

```bash
python app.py
```

**2. Access the System**

- Open your web browser and go to: **[http://127.0.0.1:5001](http://127.0.0.1:5001)**
- On the dashboard, you can **Add Users**. The system will automatically generate a downloadable QR code for them.

**3. Scan QR Codes**

- Click the **"Open Web Scanner"** button on the dashboard.
- Select your mode (**CHECK IN** or **CHECK OUT**).
- Hold the downloaded QR code up to your webcam. The system will log the attendance and display a success message!

## Project Structure

- `app.py`: Main Flask application (Dashboard + Webcam Scanner routing).
- `attendance.db`: SQLite database storing users and logs (auto-generated).
- `templates/`: HTML templates for the dashboard, scanner, and logs pages.
- `static/qrcodes/`: Directory where generated user QR codes are saved.
- `main.py` / `main_webcam.py` / `scanner.py`: Legacy standalone OpenCV scripts.
