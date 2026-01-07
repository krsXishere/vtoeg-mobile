# Complete Setup Checklist - UDP Virtual Try-On System

## Phase 1: Python Server Setup ✓

### 1.1 Prerequisites

- [ ] Python 3.6+ installed (`python3 --version`)
- [ ] pip installed (`pip --version`)
- [ ] Git (optional, untuk clone repo)

### 1.2 Install Dependencies

```bash
cd lib/services
pip install -r requirements.txt
```

- [ ] opencv-python installed
- [ ] numpy installed
- [ ] No errors during installation

### 1.3 Verify Installation

```bash
python3 -c "import cv2; import numpy; print('✓ Success')"
```

- [ ] No import errors
- [ ] Print statement shows

### 1.4 Prepare Assets

- [ ] Cek folder: `assets/png/eyeglasses/`
  - [ ] browline.png (dengan alpha channel)
  - [ ] round.png (dengan alpha channel)
  - [ ] cat-eye.png (dengan alpha channel)
- [ ] Model: `models/haarcascade_frontalface_default.xml`
  - [ ] Auto-download jika tidak ada

### 1.5 Test Camera Access (if using camera mode)

```bash
python3 << 'EOF'
import cv2
cap = cv2.VideoCapture(0)
if cap.isOpened():
    ret, frame = cap.read()
    if ret:
        print(f"✓ Camera accessible: {frame.shape}")
    cap.release()
else:
    print("✗ Camera not accessible")
EOF
```

- [ ] Camera detected
- [ ] Frame captured successfully
- [ ] macOS users: Allow camera in Privacy Settings

### 1.6 Run Python Server

#### Option A: Camera Mode

```bash
python udp_webcam_server_tryon_stable.py camera 127.0.0.1 8888
```

Expected output:

```
============================================================
UDP Server with Virtual Try-On (Stable Version)
============================================================
Mode: CAMERA
Address: 127.0.0.1:8888
...
[DETECTION] Thread started @ 10FPS
[STREAM] Thread started @ 15FPS
```

- [ ] Server started without errors
- [ ] All threads running
- [ ] Listening for clients

#### Option B: Client Mode

```bash
python udp_webcam_server_tryon_stable.py client 0.0.0.0 8888
```

Expected output:

```
Mode: CLIENT
Address: 0.0.0.0:8888
...
[SERVER] Listening for client connections...
```

- [ ] Server started in client mode
- [ ] Listening on all interfaces
- [ ] Ready to receive frames

### 1.7 Test with Python Client (Optional)

```bash
# Terminal 1: Server
python udp_webcam_server_tryon_stable.py camera

# Terminal 2: Test client
python test_client.py camera
```

- [ ] Test client connects
- [ ] Receives frames
- [ ] Stats display updated
- [ ] No frame drops (or minimal)

---

## Phase 2: Flutter Setup ✓

### 2.1 Flutter Project Structure

- [ ] `lib/pages/try_on_page.dart` exists
- [ ] `lib/services/udp_frame_receiver.dart` exists
- [ ] `lib/main.dart` updated with TryOnPage route

### 2.2 Update Server Configuration

Edit `lib/pages/try_on_page.dart`:

```dart
static const String serverHost = '127.0.0.1';  // Update if needed
static const int serverPort = 8888;
```

- [ ] Host matches Python server
- [ ] Port matches Python server

### 2.3 Verify File Structure

```
lib/
├── pages/
│   ├── welcome_page.dart
│   └── try_on_page.dart          ✓ Created
├── services/
│   ├── udp_frame_receiver.dart   ✓ Created
│   ├── udp_webcam_server_tryon_stable.py
│   ├── requirements.txt          ✓ Created
│   └── ...
└── main.dart
```

- [ ] All Flutter files present
- [ ] No import errors

### 2.4 Flutter Dependencies

Check `pubspec.yaml`:

- [ ] `flutter` and `cupertino_icons` already included
- [ ] No additional packages needed for basic UDP

### 2.5 Android/iOS Permissions

#### Android (if using mode with camera on device)

`android/app/src/main/AndroidManifest.xml`:

```xml
<uses-permission android:name="android.permission.CAMERA" />
<uses-permission android:name="android.permission.INTERNET" />
```

- [ ] CAMERA permission added
- [ ] INTERNET permission added

#### iOS (if using mode with camera on device)

`ios/Runner/Info.plist`:

```xml
<key>NSCameraUsageDescription</key>
<string>We need camera access for virtual try-on</string>
<key>NSBonjourServices</key>
<array>
  <string>_http._tcp</string>
</array>
```

- [ ] Camera permission added
- [ ] Bonjour services added

### 2.6 Build Flutter App

```bash
flutter pub get
flutter build apk      # Android
# atau
flutter build ios      # iOS
```

- [ ] No compilation errors
- [ ] Build successful

### 2.7 Run Flutter App

```bash
flutter run
```

- [ ] App launches
- [ ] TryOnPage loads
- [ ] Status shows "Disconnected"

---

## Phase 3: Integration Test ✓

### 3.1 Setup

- [ ] Python server running (camera mode recommended for testing)
- [ ] Flutter app running
- [ ] Both on same network (or both on localhost)

### 3.2 Test Connection

1. Tap "Connect" button in Flutter app
2. Check status bar:
   - [ ] Status changes to green
   - [ ] Shows "Connected to 127.0.0.1:8888"
   - [ ] Stats show "Frames: X"

### 3.3 Test Frame Display

- [ ] Frame display area shows video
- [ ] No black placeholder anymore
- [ ] Video is live (not static)

### 3.4 Test Face Detection

- [ ] Glasses appear on face in preview
- [ ] Glasses follow face movement
- [ ] Position stable (no jitter)

### 3.5 Test Commands (Optional)

```dart
// In try_on_page.dart, add button to test:
_frameReceiver.setGlasses('round');
_frameReceiver.setStabilization(false);
```

- [ ] Glasses type changes
- [ ] Stabilization toggle works

### 3.6 Performance Check

- [ ] Frame rate smooth (~15 FPS)
- [ ] No excessive lag
- [ ] Dropped frames minimal
- [ ] CPU/Memory usage reasonable

---

## Phase 4: Production Deployment ✓

### 4.1 Configuration

Update for production server:

```dart
// if server is remote:
static const String serverHost = '192.168.1.100';  // Your server IP
static const int serverPort = 8888;
```

- [ ] Correct server IP
- [ ] Firewall allows port 8888
- [ ] Network connectivity verified

### 4.2 Optimization

In Python server:

```python
self.stream_fps = 15      # Adjust for performance
self.detection_fps = 10   # Adjust for detection speed
self.jpeg_quality = 40    # Adjust for bandwidth
```

- [ ] FPS optimized for target devices
- [ ] JPEG quality balanced
- [ ] No performance bottlenecks

### 4.3 Error Handling

- [ ] Connection errors handled gracefully
- [ ] Reconnect on disconnect works
- [ ] Error messages user-friendly

### 4.4 Testing

- [ ] Tested on actual phones
- [ ] Tested on different networks
- [ ] Tested with network interruptions
- [ ] Tested with poor connection

---

## Phase 5: Troubleshooting ✓

### Common Issues & Fixes

| Issue                         | Solution                              | Status |
| ----------------------------- | ------------------------------------- | ------ |
| "Python: No module cv2"       | `pip install --upgrade opencv-python` | ✓      |
| "Flutter: Connection refused" | Check if server running               | ✓      |
| "Camera: Permission denied"   | Grant camera permission in OS         | ✓      |
| "Frame: Lag/stuttering"       | Lower FPS or JPEG quality             | ✓      |
| "Frame: Not receiving"        | Check firewall & network              | ✓      |
| "Face: Not detected"          | Check lighting & camera angle         | ✓      |

- [ ] Issues resolved
- [ ] Documented solutions

---

## Checklist Summary

- [ ] Phase 1: Python Server - Complete
- [ ] Phase 2: Flutter App - Complete
- [ ] Phase 3: Integration - Complete
- [ ] Phase 4: Deployment - Complete
- [ ] Phase 5: Troubleshooting - Complete

---

## Quick Reference

### Python Commands

```bash
# Install dependencies
pip install -r requirements.txt

# Run server (camera mode)
python udp_webcam_server_tryon_stable.py camera 127.0.0.1 8888

# Run server (client mode)
python udp_webcam_server_tryon_stable.py client 0.0.0.0 8888

# Test with Python client
python test_client.py camera
```

### Flutter Commands

```bash
# Get dependencies
flutter pub get

# Run app
flutter run

# Build APK
flutter build apk

# Build iOS
flutter build ios
```

### Verification Commands

```bash
# Check Python
python3 --version
pip --version

# Check OpenCV & numpy
python3 -c "import cv2, numpy; print('✓ OK')"

# Check Flutter
flutter --version
dart --version
```

---

**Last Updated:** 2025-12-21  
**Status:** ✅ Complete Setup Guide

Ready for production deployment! 🚀
