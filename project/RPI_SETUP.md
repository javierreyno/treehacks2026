# Raspberry Pi Setup Guide

Guide for configuring your Raspberry Pi to capture and upload plate images to the PlateIQ backend.

## Prerequisites

- Raspberry Pi (3B+, 4, or Zero 2 W recommended)
- Camera module (Pi Camera v2/v3 or USB webcam)
- Internet connection (WiFi or Ethernet)
- Python 3.7+ installed

## Hardware Setup

### 1. Connect Camera Module

**For Pi Camera (CSI):**
1. Power off Raspberry Pi
2. Connect ribbon cable to camera port
3. Enable camera: `sudo raspi-config` → Interface Options → Camera → Enable
4. Reboot: `sudo reboot`

**For USB Webcam:**
1. Plug into USB port
2. Verify: `ls /dev/video*`

### 2. Test Camera

```bash
# For Pi Camera
libcamera-hello

# For USB webcam
ffmpeg -f v4l2 -i /dev/video0 -frames 1 test.jpg
```

## Software Setup

### 1. Install Dependencies

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# For Pi Camera (newer OS)
sudo apt install -y python3-picamera2 python3-libcamera

# For older Pi Camera library
sudo apt install -y python3-picamera

# For USB webcam
sudo apt install -y python3-opencv

# Install requests library
pip3 install requests pillow
```

### 2. Create Upload Script

Create `plateiq_uploader.py`:

```python
#!/usr/bin/env python3
"""
PlateIQ Raspberry Pi Uploader
Captures plate images and uploads to PlateIQ backend
"""

import requests
import time
from datetime import datetime
from pathlib import Path

# ============ CONFIGURATION ============
BACKEND_URL = "https://your-backend.run.app/api/plates/upload"
CAPTURE_DIR = Path.home() / "plateiq_captures"
MEAL_SCHEDULE = {
    # Hour ranges for auto-detection
    "breakfast": (6, 10),
    "lunch": (11, 14),
    "dinner": (17, 21)
}
# =======================================

CAPTURE_DIR.mkdir(exist_ok=True)

def get_meal_period():
    """Auto-detect meal period based on time"""
    hour = datetime.now().hour
    for meal, (start, end) in MEAL_SCHEDULE.items():
        if start <= hour <= end:
            return meal
    return "lunch"  # default

def capture_image_picamera2():
    """Capture using picamera2 (newer library)"""
    from picamera2 import Picamera2

    camera = Picamera2()
    config = camera.create_still_configuration()
    camera.configure(config)
    camera.start()
    time.sleep(2)  # Let camera adjust

    filename = CAPTURE_DIR / f"plate_{datetime.now():%Y%m%d_%H%M%S}.jpg"
    camera.capture_file(str(filename))
    camera.stop()

    return filename

def capture_image_opencv():
    """Capture using OpenCV (USB webcam)"""
    import cv2

    camera = cv2.VideoCapture(0)
    time.sleep(2)

    ret, frame = camera.read()
    if not ret:
        raise Exception("Failed to capture image")

    filename = CAPTURE_DIR / f"plate_{datetime.now():%Y%m%d_%H%M%S}.jpg"
    cv2.imwrite(str(filename), frame)
    camera.release()

    return filename

def upload_image(image_path, meal_period=None):
    """Upload image to PlateIQ backend"""
    if meal_period is None:
        meal_period = get_meal_period()

    print(f"📸 Uploading {image_path.name}...")
    print(f"   Meal period: {meal_period}")

    with open(image_path, "rb") as f:
        files = {"file": (image_path.name, f, "image/jpeg")}
        data = {
            "meal_period": meal_period,
            "quarter": "Winter",  # Update seasonally
            "week_in_quarter": 5  # Update weekly
        }

        try:
            response = requests.post(
                BACKEND_URL,
                files=files,
                data=data,
                timeout=30
            )

            if response.status_code == 200:
                result = response.json()
                print(f"✅ Upload successful!")
                print(f"   Plate ID: {result['plate_id']}")
                print(f"   Items detected: {len(result['items'])}")
                print(f"   Estimated waste: {result['summary']['estimated_waste_g']}g")

                # Print high-risk items
                high_risk = result['summary'].get('high_risk', [])
                if high_risk:
                    print(f"   ⚠️  High waste items: {', '.join(high_risk)}")

                return result
            else:
                print(f"❌ Upload failed: {response.status_code}")
                print(f"   Response: {response.text[:200]}")
                return None

        except requests.exceptions.RequestException as e:
            print(f"❌ Network error: {e}")
            return None

def main():
    """Main capture and upload workflow"""
    print("🍽️  PlateIQ Uploader")
    print("=" * 40)

    try:
        # Try picamera2 first (Pi Camera), fall back to OpenCV (USB)
        try:
            image_path = capture_image_picamera2()
        except Exception:
            print("⚠️  Pi Camera not available, trying USB webcam...")
            image_path = capture_image_opencv()

        print(f"✓ Image captured: {image_path}")

        # Upload to backend
        result = upload_image(image_path)

        if result:
            print("\n✅ Complete!")
        else:
            print("\n⚠️  Upload failed, image saved locally")

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()
```

### 3. Configure Backend URL

Edit the script and update:
```python
BACKEND_URL = "https://plateiq-backend-xxx.run.app/api/plates/upload"
```

Replace with your actual Cloud Run URL.

### 4. Test Upload

```bash
# Make script executable
chmod +x plateiq_uploader.py

# Run test
python3 plateiq_uploader.py
```

You should see:
```
🍽️  PlateIQ Uploader
========================================
📸 Uploading plate_20250215_123045.jpg...
   Meal period: lunch
✅ Upload successful!
   Plate ID: plate_20250215_123045
   Items detected: 4
   Estimated waste: 125.5g
```

## Automatic Capture Setup

### Option 1: Scheduled Captures (Cron)

Capture at specific times each day:

```bash
# Edit crontab
crontab -e

# Add these lines (adjust times as needed):
# Capture at end of breakfast (10:30 AM)
30 10 * * * /usr/bin/python3 /home/pi/plateiq_uploader.py

# Capture at end of lunch (2:30 PM)
30 14 * * * /usr/bin/python3 /home/pi/plateiq_uploader.py

# Capture at end of dinner (8:30 PM)
30 20 * * * /usr/bin/python3 /home/pi/plateiq_uploader.py
```

### Option 2: Button-Triggered Capture

Add a physical button to trigger captures:

```python
#!/usr/bin/env python3
"""Button-triggered plate capture"""

import RPi.GPIO as GPIO
import time
from plateiq_uploader import capture_image_picamera2, upload_image

BUTTON_PIN = 17  # GPIO pin for button

GPIO.setmode(GPIO.BCM)
GPIO.setup(BUTTON_PIN, GPIO.IN, pull_up_down=GPIO.PUD_UP)

print("🍽️  PlateIQ Button Ready")
print("Press button to capture and upload...")

try:
    while True:
        # Wait for button press
        GPIO.wait_for_edge(BUTTON_PIN, GPIO.FALLING)

        print("📸 Button pressed! Capturing...")

        # Debounce
        time.sleep(0.3)

        # Capture and upload
        image_path = capture_image_picamera2()
        upload_image(image_path)

        print("✓ Ready for next capture\n")

except KeyboardInterrupt:
    print("\nExiting...")
finally:
    GPIO.cleanup()
```

Run at startup:
```bash
# Add to /etc/rc.local (before 'exit 0')
python3 /home/pi/button_capture.py &
```

### Option 3: Motion Detection

Capture when motion detected:

```python
#!/usr/bin/env python3
"""Motion-triggered capture"""

from picamera2 import Picamera2
import numpy as np
import time
from plateiq_uploader import upload_image

camera = Picamera2()
camera.start()

# Baseline image
print("Calibrating... keep area clear")
time.sleep(2)
baseline = camera.capture_array()

THRESHOLD = 30  # Adjust sensitivity
COOLDOWN = 60   # Seconds between captures

last_capture = 0

print("Motion detection active")

try:
    while True:
        current = camera.capture_array()
        diff = np.abs(current - baseline).mean()

        if diff > THRESHOLD:
            now = time.time()
            if now - last_capture > COOLDOWN:
                print("📸 Motion detected! Capturing...")
                filename = f"plate_{int(now)}.jpg"
                camera.capture_file(filename)
                upload_image(filename)
                last_capture = now

        baseline = current
        time.sleep(0.5)

except KeyboardInterrupt:
    camera.stop()
```

## Power & Placement

### Physical Placement

**Recommended setup:**
- Mount camera above waste bins or dish return area
- Height: 3-4 feet for clear plate view
- Angle: 30-45° downward
- Lighting: Ensure good overhead lighting
- Protection: Use case to protect from splashes

### Power Options

**Option 1: Wall Power**
```bash
# Use official Raspberry Pi power supply
# 5V 3A for Pi 4, 5V 2.5A for Pi 3
```

**Option 2: Battery Pack**
```bash
# Use 10,000+ mAh power bank
# Run time: ~8-12 hours (Pi Zero 2 W)
```

## Network Configuration

### WiFi Setup

```bash
# Configure WiFi
sudo raspi-config
# Network Options → Wireless LAN

# Or edit directly
sudo nano /etc/wpa_supplicant/wpa_supplicant.conf
```

Add:
```
network={
    ssid="YourNetworkName"
    psk="YourPassword"
}
```

### Static IP (Optional)

```bash
sudo nano /etc/dhcpcd.conf
```

Add:
```
interface wlan0
static ip_address=192.168.1.100/24
static routers=192.168.1.1
static domain_name_servers=8.8.8.8
```

## Troubleshooting

### Camera Issues

**"Cannot detect camera"**
```bash
# Check camera connection
vcgencmd get_camera

# Should show: supported=1 detected=1

# Enable legacy camera support
sudo raspi-config → Interface → Legacy Camera
```

**"picamera2 module not found"**
```bash
# Install for Bullseye or newer
sudo apt install python3-picamera2

# For older OS, use picamera
sudo apt install python3-picamera
```

### Network Issues

**"Connection timeout"**
```bash
# Test internet
ping -c 3 google.com

# Test backend
curl https://your-backend.run.app/health
```

**"Name resolution failed"**
```bash
# Check DNS
cat /etc/resolv.conf

# Add Google DNS if needed
echo "nameserver 8.8.8.8" | sudo tee -a /etc/resolv.conf
```

### Upload Issues

**"Connection refused"**
- Verify backend URL is correct
- Check backend is running: Visit URL in browser
- Ensure using `https://` (not `http://`)

**"CORS error" (shouldn't happen from RPi)**
- CORS only affects browsers, not RPi
- If seeing this, check your script URL

## Monitoring & Maintenance

### View Upload Logs

```bash
# If running via cron
grep CRON /var/log/syslog | tail -20

# Create custom log file
# Modify script to log to file:
import logging
logging.basicConfig(
    filename='/home/pi/plateiq.log',
    level=logging.INFO
)
```

### Storage Management

```bash
# Images are saved to ~/plateiq_captures
# Clean up old images periodically:

# Delete images older than 7 days
find ~/plateiq_captures -name "*.jpg" -mtime +7 -delete

# Add to crontab (run daily at 3 AM):
0 3 * * * find ~/plateiq_captures -name "*.jpg" -mtime +7 -delete
```

### Remote Access

```bash
# Enable SSH
sudo raspi-config → Interface → SSH → Enable

# Access remotely
ssh pi@192.168.1.100

# Or use VNC for GUI
sudo raspi-config → Interface → VNC → Enable
```

## Advanced Features

### Multi-Camera Setup

```python
# Capture from multiple cameras simultaneously
import threading

def capture_camera(camera_id, name):
    # Capture logic here
    pass

threads = [
    threading.Thread(target=capture_camera, args=(0, "Station A")),
    threading.Thread(target=capture_camera, args=(1, "Station B"))
]

for t in threads:
    t.start()
```

### Offline Mode

Buffer images when network is down:

```python
def upload_with_retry(image_path):
    retries = 3
    for i in range(retries):
        result = upload_image(image_path)
        if result:
            return True
        time.sleep(10)

    # Save to queue for later
    queue_dir = Path.home() / "plateiq_queue"
    queue_dir.mkdir(exist_ok=True)
    shutil.copy(image_path, queue_dir)
    return False
```

## Bill of Materials

**Basic Setup (~$50-100):**
- Raspberry Pi Zero 2 W: $15
- Pi Camera Module v2: $25
- MicroSD card (32GB): $10
- Power supply: $8
- Case with camera mount: $10
- Mounting hardware: $10

**Enhanced Setup (~$100-150):**
- Raspberry Pi 4 (4GB): $55
- Pi Camera HQ: $50
- Larger storage: $15
- Button module: $5
- Additional hardware: $20

## Resources

- [Raspberry Pi Documentation](https://www.raspberrypi.com/documentation/)
- [picamera2 Documentation](https://datasheets.raspberrypi.com/camera/picamera2-manual.pdf)
- [OpenCV Python Tutorial](https://docs.opencv.org/4.x/d6/d00/tutorial_py_root.html)

---

Your RPi is now ready to capture and analyze plate waste! 🍽️📸
