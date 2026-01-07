# vtoeg

A new Flutter project.

## Getting Started

This project is a starting point for a Flutter application.

A few resources to get you started if this is your first Flutter project:

- [Lab: Write your first Flutter app](https://docs.flutter.dev/get-started/codelab)
- [Cookbook: Useful Flutter samples](https://docs.flutter.dev/cookbook)

For help getting started with Flutter development, view the
[online documentation](https://docs.flutter.dev/), which offers tutorials,
samples, guidance on mobile development, and a full API reference.

## Backend UDP Server

This project includes a Python-based UDP server for virtual try-on functionality. The server handles real-time face detection and glasses overlay on webcam streams.

### Key Components

- **UDP Webcam Server**: [lib/services/udp_webcam_server_tryon_stable.py](lib/services/udp_webcam_server_tryon_stable.py) - Main server script that processes video frames, detects faces, and applies virtual glasses overlay.
- **Dependencies**: [lib/services/requirements.txt](lib/services/requirements.txt) - Lists required Python packages (OpenCV, NumPy, etc.).
- **Models**: Face detection models located in [lib/models/](lib/models/), including Haar cascades for face and eye detection.
- **Assets**: Glasses images in [assets/png/](assets/png/) for overlay effects.

### Running the Backend

1. Install Python dependencies:

   ```
   pip install -r lib/services/requirements.txt
   ```

2. Run the UDP server:
   ```
   python lib/services/udp_webcam_server_tryon_stable.py [mode] [host] [port]
   ```
   - `mode`: 'camera' (use local webcam) or 'client' (receive frames from Flutter app)
   - `host`: Server host (default: 0.0.0.0)
   - `port`: Server port (default: 8888)

The server supports bidirectional communication, allowing the Flutter app to send commands for changing glasses types and stabilization modes.
