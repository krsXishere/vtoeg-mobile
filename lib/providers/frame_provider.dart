import 'package:flutter/foundation.dart';
import 'package:camera/camera.dart';
import 'package:image/image.dart' as img;
import 'package:flutter/scheduler.dart';
import '../services/udp_frame_receiver_service.dart';

class FrameProvider with ChangeNotifier {
  // Configuration
  static const String serverHost = '192.168.1.18';
  static const int serverPort = 8888;

  // Camera
  CameraController? _cameraController;
  List<CameraDescription>? _cameras;
  bool _cameraInitialized = false;
  bool _isCapturingFrames = false;

  // UDP Client
  late UDPFrameReceiver _frameReceiver;

  // Frame state
  Uint8List? _currentFrame;
  String _status = 'Disconnected';
  String _stats = 'Not connected';

  // Getters
  CameraController? get cameraController => _cameraController;
  List<CameraDescription>? get cameras => _cameras;
  bool get cameraInitialized => _cameraInitialized;
  bool get isCapturingFrames => _isCapturingFrames;
  Uint8List? get currentFrame => _currentFrame;
  String get status => _status;
  String get stats => _stats;
  bool get isConnected => _frameReceiver.isConnected;
  UDPFrameReceiver get frameReceiver => _frameReceiver;

  FrameProvider() {
    _initializeReceiver();
  }

  /// Inisialisasi available cameras
  Future<void> initializeCameras() async {
    try {
      _cameras = await availableCameras();
      if (_cameras != null && _cameras!.isNotEmpty) {
        debugPrint('[CAMERA] Found ${_cameras!.length} camera(s)');
        // Defer notification to avoid calling during build phase
        SchedulerBinding.instance.addPostFrameCallback((_) {
          notifyListeners();
        });
      } else {
        _onErrorOccurred('No cameras available');
      }
    } catch (e) {
      _onErrorOccurred('Camera initialization error: $e');
    }
  }

  /// Setup camera controller
  Future<bool> setupCamera() async {
    try {
      if (_cameras == null || _cameras!.isEmpty) {
        _onErrorOccurred('No cameras available');
        return false;
      }

      // Gunakan front camera (selfie)
      CameraDescription camera = _cameras!.first;
      for (var cam in _cameras!) {
        if (cam.lensDirection == CameraLensDirection.front) {
          camera = cam;
          break;
        }
      }

      debugPrint('[CAMERA] Setting up camera: ${camera.name}');

      _cameraController = CameraController(
        camera,
        ResolutionPreset.high, // 720p (1280x720) for better quality
        imageFormatGroup: ImageFormatGroup.yuv420,
        enableAudio: false,
      );

      debugPrint('[CAMERA] Initializing controller...');
      await _cameraController!.initialize();

      debugPrint('[CAMERA] Controller initialized successfully');

      _cameraInitialized = true;
      // Defer notification to avoid calling during build phase
      SchedulerBinding.instance.addPostFrameCallback((_) {
        notifyListeners();
      });

      debugPrint('[CAMERA] Camera setup completed: ${camera.name}');
      return true;
    } catch (e) {
      debugPrint('[CAMERA] Setup error: $e');
      _onErrorOccurred('Camera setup error: $e');
      return false;
    }
  }

  /// Inisialisasi UDP frame receiver
  void _initializeReceiver() {
    _frameReceiver = UDPFrameReceiver(
      serverHost: serverHost,
      serverPort: serverPort,
      onFrameReceived: _onFrameReceived,
      onStatusChanged: _onStatusChanged,
      onError: _onErrorOccurred,
    );
  }

  /// Callback saat frame baru diterima
  void _onFrameReceived(Uint8List frameData) {
    _currentFrame = frameData;
    _stats = _frameReceiver.getStats();
    // Defer notification to avoid calling during build phase
    SchedulerBinding.instance.addPostFrameCallback((_) {
      notifyListeners();
    });
  }

  /// Callback saat status berubah
  void _onStatusChanged(String status) {
    _status = status;
    // Defer notification to avoid calling during build phase
    SchedulerBinding.instance.addPostFrameCallback((_) {
      notifyListeners();
    });
  }

  /// Callback saat error terjadi
  void _onErrorOccurred(String error) {
    _status = 'Error: $error';
    // Defer notification to avoid calling during build phase
    SchedulerBinding.instance.addPostFrameCallback((_) {
      notifyListeners();
    });
    debugPrint('[ERROR] $_status');
  }

  /// Kirim command untuk ganti tipe kacamata ke server
  Future<void> changeGlassesType(String glassesType) async {
    try {
      if (_frameReceiver.isConnected) {
        await _frameReceiver.sendCommand('GLASSES:$glassesType');
        debugPrint('[GLASSES] Changed to: $glassesType');
      }
    } catch (e) {
      debugPrint('[GLASSES] Error changing glasses: $e');
    }
  }

  /// Connect ke server
  Future<void> connect() async {
    try {
      // Setup camera jika belum
      if (!_cameraInitialized) {
        if (!await setupCamera()) return;
      }

      // Connect UDP
      final success = await _frameReceiver.connect();
      if (!success) {
        _onStatusChanged('Failed to connect to server');
        return;
      }

      // Start camera frame capture
      await startCapture();
    } catch (e) {
      _onErrorOccurred('Connect error: $e');
    }
  }

  /// Start camera capture dan streaming
  Future<void> startCapture() async {
    try {
      if (!_cameraInitialized) {
        debugPrint('[CAPTURE] Camera not initialized, aborting capture');
        _onErrorOccurred('Camera not initialized');
        return;
      }

      debugPrint('[CAPTURE] Starting frame capture...');
      _isCapturingFrames = true;
      _onStatusChanged('Capturing frames...');
      // Defer notification to avoid calling during build phase
      SchedulerBinding.instance.addPostFrameCallback((_) {
        notifyListeners();
      });

      // Start stream listener
      _cameraController!.startImageStream((CameraImage image) async {
        if (!_isCapturingFrames) return;

        try {
          // Convert CameraImage to JPEG
          final jpegData = await _convertCameraImageToJpeg(image);
          if (jpegData != null) {
            // Send ke server
            final sent = await _frameReceiver.sendFrame(jpegData);
            if (!sent) {
              debugPrint('[CAPTURE] Failed to send frame');
            }
          }
        } catch (e) {
          debugPrint('[CAPTURE] Error converting/sending frame: $e');
        }
      });

      debugPrint('[CAPTURE] Frame capture started successfully');
    } catch (e) {
      debugPrint('[CAPTURE] Start error: $e');
      _onErrorOccurred('Capture error: $e');
      _isCapturingFrames = false;
    }
  }

  /// Stop camera capture
  Future<void> stopCapture() async {
    try {
      if (_isCapturingFrames && _cameraController != null) {
        await _cameraController!.stopImageStream();
        _isCapturingFrames = false;
        // Defer notification to avoid calling during build phase
        SchedulerBinding.instance.addPostFrameCallback((_) {
          notifyListeners();
        });
        debugPrint('[CAMERA] Frame capture stopped');
      }
    } catch (e) {
      debugPrint('[CAMERA] Stop capture error: $e');
    }
  }

  /// Convert CameraImage (YUV420) ke JPEG bytes dengan rotasi 90 derajat
  Future<Uint8List?> _convertCameraImageToJpeg(CameraImage image) async {
    try {
      // For YUV420 format (common on mobile)
      if (image.format.group == ImageFormatGroup.yuv420) {
        final int width = image.width;
        final int height = image.height;

        // Create RGBA image
        final rgbaImage = img.Image(
          width: width,
          height: height,
          numChannels: 4,
        );

        // YUV420 to RGB conversion
        final yPlane = image.planes[0].bytes;
        final uPlane = image.planes[1].bytes;
        final vPlane = image.planes[2].bytes;

        final yRowStride = image.planes[0].bytesPerRow;
        final uvRowStride = image.planes[1].bytesPerRow;
        final uvPixelStride = image.planes[1].bytesPerPixel ?? 1;

        for (int y = 0; y < height; y++) {
          for (int x = 0; x < width; x++) {
            final yIndex = y * yRowStride + x;
            final uvIndex = (y ~/ 2) * uvRowStride + (x ~/ 2) * uvPixelStride;

            final yValue = yPlane[yIndex];
            final uValue = uPlane[uvIndex];
            final vValue = vPlane[uvIndex];

            // YUV420 to RGB conversion formula
            final r = (yValue + 1.402 * (vValue - 128)).clamp(0, 255).toInt();
            final g =
                (yValue - 0.344136 * (uValue - 128) - 0.714136 * (vValue - 128))
                    .clamp(0, 255)
                    .toInt();
            final b = (yValue + 1.772 * (uValue - 128)).clamp(0, 255).toInt();

            // Set pixel using setPixelRgba
            rgbaImage.setPixelRgba(x, y, r, g, b, 255);
          }
        }

        // Rotate 90 derajat counter-clockwise (ke kiri)
        final rotatedImage = img.copyRotate(rgbaImage, angle: 270);

        // Encode ke JPEG dengan kualitas 50 untuk performa network lebih baik
        final jpegData = img.encodeJpg(rotatedImage, quality: 50);
        return Uint8List.fromList(jpegData);
      } else if (image.format.group == ImageFormatGroup.nv21) {
        // NV21 format alternative
        final rgbaImage = img.Image(
          width: image.width,
          height: image.height,
          numChannels: 4,
        );
        final yPlane = image.planes[0].bytes;
        final uvPlane = image.planes[1].bytes;

        final yRowStride = image.planes[0].bytesPerRow;
        final uvRowStride = image.planes[1].bytesPerRow;

        for (int y = 0; y < image.height; y++) {
          for (int x = 0; x < image.width; x++) {
            final yIndex = y * yRowStride + x;
            final uvIndex = (y ~/ 2) * uvRowStride + ((x ~/ 2) * 2);

            final yValue = yPlane[yIndex];
            final vValue = uvPlane[uvIndex];
            final uValue = uvPlane[uvIndex + 1];

            final r = (yValue + 1.402 * (vValue - 128)).clamp(0, 255).toInt();
            final g =
                (yValue - 0.344136 * (uValue - 128) - 0.714136 * (vValue - 128))
                    .clamp(0, 255)
                    .toInt();
            final b = (yValue + 1.772 * (uValue - 128)).clamp(0, 255).toInt();

            rgbaImage.setPixelRgba(x, y, r, g, b, 255);
          }
        }

        // Rotate 90 derajat counter-clockwise (ke kiri)
        final rotatedImage = img.copyRotate(rgbaImage, angle: 90);

        final jpegData = img.encodeJpg(rotatedImage, quality: 50);
        return Uint8List.fromList(jpegData);
      } else {
        debugPrint('[CONVERT] Unsupported image format: ${image.format.group}');
      }
    } catch (e) {
      debugPrint('[CONVERT] Error: $e');
    }
    return null;
  }

  /// Disconnect dari server
  Future<void> disconnect() async {
    try {
      await stopCapture();
      await _frameReceiver.disconnect();
      _currentFrame = null;
      _stats = 'Not connected';
      // Defer notification to avoid calling during build phase
      SchedulerBinding.instance.addPostFrameCallback((_) {
        notifyListeners();
      });
    } catch (e) {
      _onErrorOccurred('Disconnect error: $e');
    }
  }

  @override
  void dispose() {
    stopCapture();
    _cameraController?.dispose();
    _frameReceiver.disconnect();
    super.dispose();
  }
}
