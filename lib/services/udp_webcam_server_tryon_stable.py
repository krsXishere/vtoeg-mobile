import cv2
import socket
import struct
import threading
import time
import math
import os
import platform
from collections import deque
import numpy as np

class UDPWebcamServerStable:
    """
    UDP Webcam Server dengan Virtual Try-On yang stabil.
    Menggunakan dual-thread architecture untuk memisahkan deteksi dan streaming.
    """
    
    def __init__(self, host='127.0.0.1', port=8888, mode='camera'):
        self.host = host
        self.port = port
        self.server_socket = None
        self.clients = set()
        self.camera = None
        self.running = False
        self.sequence_number = 0
        
        # Mode: 'camera' (ambil dari kamera lokal) atau 'client' (terima dari Flutter client)
        self.mode = mode
        
        # Optimized settings
        self.max_packet_size = 32768
        self.stream_fps = 15  # FPS untuk streaming
        self.detection_fps = 10  # FPS untuk deteksi (lebih rendah untuk efisiensi)
        self.jpeg_quality = 50  # Balanced quality for network performance
        self.frame_width = 1280  # Capture size (increased for better quality)
        self.frame_height = 720
        
        # Output size (ukuran display) - 720p for better network performance
        self.output_width = 720  # Portrait orientation (720x1280)
        self.output_height = 1280
        
        # Performance monitoring
        self.stream_interval = 1.0 / self.stream_fps
        self.detection_interval = 1.0 / self.detection_fps
        
        # Face detection and glasses overlay
        self.face_cascade = None
        self.eye_cascade = None  # Custom cascade untuk deteksi mata
        self.glasses_images = {}
        self.current_glasses = "browline"  # Default glasses
        
        # Stabilization mode toggle
        self.use_stabilization = True  # True = hybrid (haarcascade + custom), False = custom only
        
        # Shared state between threads (thread-safe)
        self.lock = threading.Lock()
        self.latest_faces = []  # Posisi wajah terakhir dari detection thread
        self.last_detection_time = 0  # Timestamp deteksi terakhir
        self.face_cache_timeout = 0.5  # Gunakan cache selama 0.5 detik
        
        # Smoothing buffer (hanya digunakan di overlay thread)
        self.eye_positions = deque(maxlen=5)
        
        # Latest frame from camera atau dari client
        self.latest_frame = None
        
        # Buffer untuk frame input dari client (untuk mode 'client')
        self.client_frames = {}  # {client_addr: [frame_buffer, last_sequence]}
        self.received_frames_lock = threading.Lock()
        
        # Initialize face detection
        self.initialize_face_detection()
        
    def initialize_face_detection(self):
        """Load face cascade and glasses images"""
        print("Loading face detection models...")
        
        # Load face cascade (HARUS menggunakan OpenCV default untuk deteksi wajah yang stabil)
        # Custom cascade milik user adalah untuk deteksi mata/eyeglasses, bukan wajah!
        face_cascade_path = None
        
        # Try to get OpenCV default face cascade
        try:
            if hasattr(cv2, 'data') and hasattr(cv2.data, 'haarcascades'):
                face_cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
        except:
            pass
        
        # Fallback paths
        if face_cascade_path is None or not os.path.exists(face_cascade_path):
            # Try downloading from GitHub
            try:
                import urllib.request
                cascade_url = 'https://raw.githubusercontent.com/opencv/opencv/master/data/haarcascades/haarcascade_frontalface_default.xml'
                face_cascade_path = 'haarcascade_frontalface_default.xml'
                if not os.path.exists(face_cascade_path):
                    print(f"  Downloading frontalface cascade from GitHub...")
                    urllib.request.urlretrieve(cascade_url, face_cascade_path)
            except Exception as e:
                print(f"  Failed to download cascade: {e}")
                face_cascade_path = 'haarcascade_frontalface_default.xml'
        
        self.face_cascade = cv2.CascadeClassifier(face_cascade_path)
        
        if self.face_cascade.empty():
            print("  Face cascade failed to load - CRITICAL ERROR")
            self.face_cascade = None
        else:
            print(f"  Face cascade loaded (frontalface): {face_cascade_path}")
        
        # Load custom eye/eyeglasses cascade untuk deteksi presisi
        eye_cascade_path = '../../models/cascade.xml'
        if os.path.exists(eye_cascade_path):
            self.eye_cascade = cv2.CascadeClassifier(eye_cascade_path)
            if self.eye_cascade.empty():
                print("  Custom eye cascade failed to load")
                self.eye_cascade = None
            else:
                print(f"  Custom eye cascade loaded: {eye_cascade_path}")
        else:
            print(f"  Custom eye cascade not found: {eye_cascade_path}")
            print("  Will use face proportion estimation for eye position")
        
        # Load glasses images
        glasses_dir = '../../assets/png'
        glasses_files = {
            'browline': 'browline.png',
            'round': 'round.png',
            'cat-eye': 'cat-eye.png'
        }
        
        for name, filename in glasses_files.items():
            path = os.path.join(glasses_dir, filename)
            if os.path.exists(path):
                img = cv2.imread(path, cv2.IMREAD_UNCHANGED)
                if img is not None:
                    self.glasses_images[name] = img
                    print(f"  Loaded {name} glasses: {img.shape}")
            else:
                print(f"  Glasses not found: {path}")
        
        if len(self.glasses_images) == 0:
            print("  No glasses loaded, overlay will be disabled")
    
    def set_glasses_type(self, glasses_type):
        """Change current glasses type"""
        if glasses_type in self.glasses_images:
            with self.lock:
                self.current_glasses = glasses_type
                # Reset smoothing buffer saat ganti kacamata
                self.eye_positions.clear()
            print(f"Switched to {glasses_type} glasses")
            return True
        return False
    
    def set_stabilization_mode(self, enable):
        """
        Toggle stabilization mode:
        - True: Hybrid (haarcascade_frontalface + custom eye cascade)
        - False: Custom cascade only (models/cascade.xml for face detection)
        """
        with self.lock:
            self.use_stabilization = enable
            self.eye_positions.clear()  # Clear buffer saat ganti mode
        
        mode_str = "Hybrid (Haarcascade + Custom)" if enable else "Custom Only"
        print(f"[MODE] Stabilization: {'ON' if enable else 'OFF'} ({mode_str})")
        
        if not enable:
            print("[MODE] ⚠️  Custom Only mode: cascade.xml tidak dioptimalkan untuk deteksi wajah penuh")
            print("[MODE] ⚠️  Deteksi mungkin tidak stabil. Gunakan Hybrid mode untuk hasil terbaik.")
        
        return True
    
    def estimate_eye_region(self, face, gray_frame=None):
        """
        Deteksi posisi mata:
        1. Jika eye_cascade tersedia, gunakan untuk deteksi presisi
        2. Fallback ke estimasi proporsi wajah
        """
        fx, fy, fw, fh = face
        
        # Try custom eye cascade first (jika tersedia dan frame grayscale diberikan)
        if self.eye_cascade is not None and gray_frame is not None:
            # Crop region wajah untuk deteksi mata
            face_roi = gray_frame[fy:fy+fh, fx:fx+fw]
            
            try:
                # Deteksi mata di dalam region wajah dengan parameter yang lebih ketat
                eyes = self.eye_cascade.detectMultiScale(
                    face_roi, 
                    scaleFactor=1.1, 
                    minNeighbors=3,
                    minSize=(int(fw * 0.2), int(fh * 0.1)),  # Minimal 20% lebar wajah
                    maxSize=(int(fw * 0.8), int(fh * 0.4))   # Maksimal 80% lebar wajah
                )
                
                if len(eyes) > 0:
                    # Ambil deteksi mata pertama (atau yang paling atas)
                    ex, ey, ew, eh = eyes[0]
                    
                    # Convert koordinat relatif ke absolut
                    eye_x = fx + ex
                    eye_y = fy + ey
                    eye_w = ew
                    eye_h = eh
                    
                    return (eye_x, eye_y, eye_w, eye_h, fx, fy, fw, fh)
            except Exception as e:
                # Jika error, fallback ke estimasi
                pass
        
        # Fallback: Estimasi posisi area mata berdasarkan proporsi wajah
        eye_x = int(fx + fw * 0.05)  # Geser sedikit dari kiri
        eye_y = int(fy + fh * 0.4)   # Posisi vertikal 40% dari tinggi wajah
        eye_w = int(fw * 0.9)        # Lebar area mata 90% dari lebar wajah
        eye_h = int(fh * 0.9)        # Tinggi area mata 90% dari tinggi wajah
        
        return (eye_x, eye_y, eye_w, eye_h, fx, fy, fw, fh)
    
    def overlay_glasses_stable(self, frame, faces, gray_frame=None):
        """
        Apply glasses overlay dengan kombinasi:
        1. Face detection: haarcascade_frontalface_default.xml (robust)
        2. Eye detection: cascade.xml custom (presisi)
        3. Fallback: estimasi proporsi wajah
        """
        if self.face_cascade is None or len(self.glasses_images) == 0:
            return frame
        
        if self.current_glasses not in self.glasses_images:
            return frame
        
        glasses_img = self.glasses_images[self.current_glasses]
        result_frame = frame.copy()
        
        # Deteksi/estimasi posisi mata dari wajah
        estimated_eyes = []
        for face in faces:
            eye_region = self.estimate_eye_region(face, gray_frame)
            estimated_eyes.append(eye_region)
        
        # Apply smoothing (deque maxlen=5)
        if estimated_eyes:
            self.eye_positions.append(estimated_eyes[0])
            
            if len(self.eye_positions) > 0:
                # Ambil rata-rata dari buffer
                avg_x = int(np.mean([p[0] for p in self.eye_positions]))
                avg_y = int(np.mean([p[1] for p in self.eye_positions]))
                avg_w = int(np.mean([p[2] for p in self.eye_positions]))
                avg_h = int(np.mean([p[3] for p in self.eye_positions]))
                avg_fx = int(np.mean([p[4] for p in self.eye_positions]))
                avg_fy = int(np.mean([p[5] for p in self.eye_positions]))
                avg_fw = int(np.mean([p[6] for p in self.eye_positions]))
                avg_fh = int(np.mean([p[7] for p in self.eye_positions]))
                
                smoothed_eyes = [(avg_x, avg_y, avg_w, avg_h, avg_fx, avg_fy, avg_fw, avg_fh)]
            else:
                smoothed_eyes = estimated_eyes
        else:
            smoothed_eyes = []
        
        # Apply overlay untuk setiap mata yang terdeteksi
        for (x, y, w, h, fx, fy, fw, fh) in smoothed_eyes:
            # Hitung rasio aspek asli kacamata
            orig_h, orig_w = glasses_img.shape[:2]
            aspect_ratio = orig_h / orig_w
            
            # Gunakan rasio wajah untuk koreksi proporsional
            face_ratio = fw / fh
            scale_correction = 1.2 if face_ratio > 0.75 else 1.0
            
            # Sesuaikan ukuran target (logika dari tryon_webcam.py)
            target_w = int(fw * 1.90 * scale_correction)
            target_h = int(target_w * aspect_ratio * 1.6)
            
            # Batasi tinggi maksimum
            max_h = int(fh * 1.00)
            if target_h > max_h:
                target_h = max_h
                target_w = int(target_h / aspect_ratio)
            
            # Resize glasses dengan INTER_AREA untuk hasil halus
            glasses_resized = cv2.resize(glasses_img, (target_w, target_h), interpolation=cv2.INTER_AREA)
            
            # Posisikan kacamata
            y_offset = y - int(target_h * 0.50)
            x_offset = fx + int((fw - target_w) / 2)
            
            # Pastikan dalam batas frame
            y1, y2 = max(0, y_offset), min(result_frame.shape[0], y_offset + glasses_resized.shape[0])
            x1, x2 = max(0, x_offset), min(result_frame.shape[1], x_offset + glasses_resized.shape[1])
            
            overlay_h = y2 - y1
            overlay_w = x2 - x1
            if overlay_h <= 0 or overlay_w <= 0:
                continue
            
            glasses_crop = glasses_resized[:overlay_h, :overlay_w]
            roi = result_frame[y1:y2, x1:x2]
            
            # Alpha blending (identik dengan tryon_webcam.py)
            if glasses_crop.shape[2] == 4:
                alpha = glasses_crop[:, :, 3] / 255.0
                for c in range(3):
                    roi[:, :, c] = (1 - alpha) * roi[:, :, c] + alpha * glasses_crop[:, :, c]
                result_frame[y1:y2, x1:x2] = roi
        
        return result_frame
    
    def initialize_camera(self):
        """Initialize camera with platform-specific backends"""
        print("Initializing camera...")
        
        system = platform.system()
        
        backends = []
        if system == "Darwin":  # macOS
            backends = [cv2.CAP_AVFOUNDATION, 0]
        elif system == "Windows":
            backends = [cv2.CAP_DSHOW, 0]
        else:  # Linux
            backends = [cv2.CAP_V4L2, 0]
        
        for backend in backends:
            print(f"Trying camera backend: {backend}")
            try:
                self.camera = cv2.VideoCapture(0, backend) if isinstance(backend, int) and backend > 0 else cv2.VideoCapture(0)
                
                if self.camera.isOpened():
                    self.camera.set(cv2.CAP_PROP_FRAME_WIDTH, self.frame_width)
                    self.camera.set(cv2.CAP_PROP_FRAME_HEIGHT, self.frame_height)
                    self.camera.set(cv2.CAP_PROP_FPS, self.stream_fps)
                    self.camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    
                    ret, frame = self.camera.read()
                    if ret and frame is not None:
                        actual_width = int(self.camera.get(cv2.CAP_PROP_FRAME_WIDTH))
                        actual_height = int(self.camera.get(cv2.CAP_PROP_FRAME_HEIGHT))
                        print(f"Camera ready: {actual_width}x{actual_height} @ {self.stream_fps}FPS")
                        return True
                    else:
                        self.camera.release()
            except Exception as e:
                print(f"  Backend failed: {e}")
                continue
        
        print("Camera initialization failed")
        return False
    
    def detection_thread(self):
        """
        Thread untuk deteksi wajah (berjalan pada detection_fps).
        Update variabel global latest_faces.
        """
        print(f"[DETECTION] Thread started @ {self.detection_fps}FPS")
        last_detection_time = 0
        
        while self.running:
            current_time = time.time()
            
            # Rate limiting untuk deteksi
            if current_time - last_detection_time < self.detection_interval:
                time.sleep(0.01)
                continue
            
            # Ambil frame terbaru
            with self.lock:
                if self.latest_frame is None:
                    time.sleep(0.01)
                    continue
                frame = self.latest_frame.copy()
                use_stabilization = self.use_stabilization
            
            # Deteksi wajah
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            
            # Pilih cascade berdasarkan mode
            if use_stabilization:
                # Mode Hybrid: gunakan haarcascade_frontalface_default.xml
                try:
                    faces = self.face_cascade.detectMultiScale(gray, 1.1, 5)
                except Exception as e:
                    print(f"[DETECTION:Hybrid] Error: {e}, fallback to empty")
                    faces = []
            else:
                # Mode Custom Only: gunakan cascade.xml untuk deteksi wajah
                # Note: Custom cascade mungkin tidak optimal untuk full face detection
                try:
                    if self.eye_cascade:
                        # Custom cascade dengan parameter yang lebih permisif
                        faces = self.eye_cascade.detectMultiScale(
                            gray, 
                            scaleFactor=1.05,  # Lebih halus
                            minNeighbors=3,     # Lebih toleran
                            minSize=(80, 80),   # Minimal size untuk wajah
                            maxSize=(400, 400)  # Maksimal size
                        )
                    else:
                        # Fallback ke face cascade jika eye cascade tidak ada
                        faces = self.face_cascade.detectMultiScale(gray, 1.1, 5)
                except Exception as e:
                    print(f"[DETECTION:Custom] Error: {e}, fallback to face cascade")
                    # Jika custom cascade error, fallback ke face cascade
                    try:
                        faces = self.face_cascade.detectMultiScale(gray, 1.1, 5)
                    except:
                        faces = []
            
            # Update latest_faces
            with self.lock:
                self.latest_faces = list(faces)
                self.last_detection_time = current_time
            
            # Log deteksi
            if len(faces) > 0:
                fx, fy, fw, fh = faces[0]
                mode_str = "Hybrid" if use_stabilization else "Custom"
                print(f"[DETECTION:{mode_str}] Face at ({fx}, {fy}, {fw}, {fh})")
            
            last_detection_time = current_time
    
    def get_cached_faces(self):
        """
        Ambil posisi wajah dengan caching.
        Jika tidak ada deteksi baru < 0.5 detik, gunakan posisi terakhir.
        Jika > 0.5 detik, hapus cache.
        """
        with self.lock:
            current_time = time.time()
            time_since_detection = current_time - self.last_detection_time
            
            if time_since_detection > self.face_cache_timeout:
                # Cache expired, hapus buffer dan kembalikan kosong
                if len(self.latest_faces) > 0:
                    print("[STREAM] Face cache expired, clearing buffer")
                    self.eye_positions.clear()
                return []
            else:
                # Gunakan cache
                return self.latest_faces.copy()
    
    def resize_frame_to_display(self, frame):
        """Resize frame ke output size dengan maintain aspect ratio dan center crop"""
        h, w = frame.shape[:2]
        target_w, target_h = self.output_width, self.output_height
        
        # Calculate scaling factor (fill entire display)
        scale_w = target_w / w
        scale_h = target_h / h
        scale = max(scale_w, scale_h)
        
        # Calculate new size after scaling
        new_w = int(w * scale)
        new_h = int(h * scale)
        
        # Resize dengan maintain aspect ratio
        resized = cv2.resize(frame, (new_w, new_h), interpolation=cv2.INTER_LINEAR)
        
        # Center crop to exact output size
        if new_w > target_w:
            start_x = (new_w - target_w) // 2
            resized = resized[:, start_x:start_x + target_w]
        
        if new_h > target_h:
            start_y = (new_h - target_h) // 2
            resized = resized[start_y:start_y + target_h, :]
        
        # Pastikan exact size
        if resized.shape[1] != target_w or resized.shape[0] != target_h:
            resized = cv2.resize(resized, (target_w, target_h), interpolation=cv2.INTER_LINEAR)
        
        return resized
    
    def broadcast_thread(self):
        """
        Thread untuk streaming (berjalan pada stream_fps).
        Bisa dari kamera lokal (mode 'camera') atau dari frame client (mode 'client').
        """
        print(f"[STREAM] Thread started @ {self.stream_fps}FPS (Mode: {self.mode})")
        print(f"[STREAM] Output size: {self.output_width}x{self.output_height}")
        last_frame_time = 0
        
        while self.running:
            current_time = time.time()
            
            # Skip jika tidak ada client
            if len(self.clients) == 0:
                time.sleep(0.1)
                continue
            
            # Rate limiting untuk streaming
            if current_time - last_frame_time < self.stream_interval:
                time.sleep(0.01)
                continue
            
            # Ambil frame sesuai mode
            frame = None
            if self.mode == 'camera':
                # Baca frame dari kamera lokal
                if self.camera is not None:
                    ret, frame = self.camera.read()
                    if not ret:
                        print("[STREAM] Failed to read frame from camera")
                        time.sleep(0.01)
                        continue
                else:
                    time.sleep(0.01)
                    continue
            else:
                # Ambil frame terbaru dari client
                with self.lock:
                    if self.latest_frame is not None:
                        frame = self.latest_frame.copy()
                
                if frame is None:
                    time.sleep(0.01)
                    continue
            
            # Update latest_frame untuk detection thread (jika dari kamera)
            if self.mode == 'camera':
                with self.lock:
                    self.latest_frame = frame.copy()
            
            # Ambil posisi wajah dengan caching
            faces = self.get_cached_faces()
            
            # Apply overlay jika ada wajah
            processed_frame = frame
            if len(faces) > 0:
                # Convert ke grayscale untuk eye detection
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                processed_frame = self.overlay_glasses_stable(frame, faces, gray)
            
            # Resize ke output size
            output_frame = self.resize_frame_to_display(processed_frame)
            
            # Encode JPEG
            encode_param = [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality]
            result, encoded_img = cv2.imencode('.jpg', output_frame, encode_param)
            
            if result:
                frame_data = encoded_img.tobytes()
                self.send_frame_to_clients(frame_data)
                
                # Log streaming
                if self.sequence_number % 60 == 1:
                    print(f"[STREAM] Frame sent to {len(self.clients)} clients [{self.current_glasses}]")
                
                last_frame_time = current_time
            else:
                print("[STREAM] Failed to encode frame")
    
    def send_frame_to_clients(self, frame_data):
        """Send frame data via UDP packets"""
        if not frame_data or len(self.clients) == 0:
            return
        
        self.sequence_number = (self.sequence_number + 1) % 65536
        frame_size = len(frame_data)
        
        header_size = 16  # FRAM(4) + sequence(4) + total_packets(4) + packet_index(4)
        payload_size = self.max_packet_size - header_size
        total_packets = math.ceil(frame_size / payload_size)
        
        for client_addr in self.clients.copy():
            try:
                for packet_index in range(total_packets):
                    start_pos = packet_index * payload_size
                    end_pos = min(start_pos + payload_size, frame_size)
                    
                    # Format: FRAM + sequence + total_packets + packet_index + data
                    header = b'FRAM' + struct.pack("!III", self.sequence_number, total_packets, packet_index)
                    udp_packet = header + frame_data[start_pos:end_pos]
                    
                    self.server_socket.sendto(udp_packet, client_addr)
                    
            except Exception as e:
                print(f"[STREAM] Send error {client_addr}: {e}")
                self.clients.discard(client_addr)
    
    def start_server(self):
        """Start UDP server and all threads"""
        # Inisialisasi kamera hanya jika mode 'camera'
        if self.mode == 'camera':
            if not self.initialize_camera():
                print("[ERROR] Failed to initialize camera in 'camera' mode")
                return
        else:
            print("[SERVER] Mode 'client' - skipping camera initialization")
        
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 655360)
        self.server_socket.bind((self.host, self.port))
        
        print(f"\n{'='*60}")
        print(f"UDP Server with Virtual Try-On (Stable Version)")
        print(f"{'='*60}")
        print(f"Mode: {self.mode.upper()}")
        print(f"Address: {self.host}:{self.port}")
        if self.mode == 'camera':
            print(f"Capture: {self.frame_width}x{self.frame_height}")
        print(f"Output: {self.output_width}x{self.output_height}")
        print(f"Stream FPS: {self.stream_fps}")
        print(f"Detection FPS: {self.detection_fps}")
        print(f"Quality: JPEG Q{self.jpeg_quality}")
        print(f"Glasses: {list(self.glasses_images.keys())}")
        print(f"Current: {self.current_glasses}")
        print(f"Cache timeout: {self.face_cache_timeout}s")
        print(f"{'='*60}\n")
        
        self.running = True
        
        # Start threads
        threading.Thread(target=self.listen_for_clients, daemon=True).start()
        threading.Thread(target=self.detection_thread, daemon=True).start()
        threading.Thread(target=self.broadcast_thread, daemon=True).start()
        
        try:
            while self.running:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\nServer stopped by user")
        finally:
            self.stop_server()
    
    def listen_for_clients(self):
        """Listen for client registration and commands"""
        self.server_socket.settimeout(1.0)
        print("[SERVER] Listening for client connections...")
        print(f"[SERVER] Mode: {self.mode}")
        
        while self.running:
            try:
                data, addr = self.server_socket.recvfrom(65536)  # Terima paket lebih besar untuk frame data
                
                # Cek apakah ini kontrol command atau frame data
                if len(data) < 4:
                    # Command kecil
                    message = data.decode('utf-8', errors='ignore')
                    self._handle_command(message, addr)
                else:
                    # Cek header untuk mendeteksi frame data
                    # Frame data format: [FRAME_MARKER(4 bytes)][sequence(4 bytes)][total_packets(4 bytes)]
                    # [packet_index(4 bytes)][jpeg_data...]
                    try:
                        if data[:4] == b'FRAM':
                            # Ini adalah frame data dari client
                            if self.mode == 'client':
                                self._handle_frame_data(data, addr)
                        else:
                            # Coba parse sebagai command
                            message = data[:100].decode('utf-8', errors='ignore').split('\x00')[0]
                            self._handle_command(message, addr)
                    except:
                        pass
                        
            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    print(f"[SERVER] Client error: {e}")
    
    def _handle_command(self, message, addr):
        """Handle command dari client"""
        if message == "REGISTER":
            if addr not in self.clients:
                self.clients.add(addr)
                print(f"[SERVER] Client connected: {addr} (Total: {len(self.clients)})")
                # Initialize frame buffer untuk client ini jika mode 'client'
                if self.mode == 'client':
                    with self.received_frames_lock:
                        self.client_frames[addr] = {'packets': {}, 'last_sequence': -1}
            self.server_socket.sendto("REGISTERED".encode('utf-8'), addr)
        
        elif message == "UNREGISTER":
            self.clients.discard(addr)
            # Hapus buffer frame untuk client ini
            if self.mode == 'client':
                with self.received_frames_lock:
                    self.client_frames.pop(addr, None)
            print(f"[SERVER] Client disconnected: {addr}")
        
        elif message.startswith("GLASSES:"):
            glasses_type = message.split(":", 1)[1]
            if self.set_glasses_type(glasses_type):
                self.server_socket.sendto(f"OK:{glasses_type}".encode('utf-8'), addr)
            else:
                self.server_socket.sendto(f"ERROR:Unknown glasses".encode('utf-8'), addr)
        
        elif message.startswith("STABILIZE:"):
            mode = message.split(":", 1)[1]
            enable = mode.upper() == "ON"
            self.set_stabilization_mode(enable)
            self.server_socket.sendto(f"OK:STABILIZE:{mode}".encode('utf-8'), addr)
        
        elif message.startswith("MODE:"):
            new_mode = message.split(":", 1)[1].lower()
            if new_mode in ['camera', 'client']:
                self.mode = new_mode
                print(f"[SERVER] Mode switched to: {self.mode}")
                self.server_socket.sendto(f"OK:MODE:{new_mode}".encode('utf-8'), addr)
            else:
                self.server_socket.sendto(f"ERROR:Invalid mode".encode('utf-8'), addr)
    
    def _handle_frame_data(self, data, addr):
        """Handle frame data yang diterima dari client (mode 'client')"""
        try:
            # Parse header: FRAM(4) + sequence(4) + total_packets(4) + packet_index(4) + data
            if len(data) < 16:
                return
            
            frame_marker = data[:4]
            sequence = struct.unpack("!I", data[4:8])[0]
            total_packets = struct.unpack("!I", data[8:12])[0]
            packet_index = struct.unpack("!I", data[12:16])[0]
            packet_data = data[16:]
            
            # Inisialisasi atau dapatkan buffer untuk sequence ini
            with self.received_frames_lock:
                if addr not in self.client_frames:
                    self.client_frames[addr] = {'packets': {}, 'last_sequence': -1}
                
                client_buffer = self.client_frames[addr]
                
                # Jika sequence baru, reset buffer
                if sequence != client_buffer.get('current_sequence', -1):
                    client_buffer['packets'] = {}
                    client_buffer['current_sequence'] = sequence
                
                # Simpan packet
                client_buffer['packets'][packet_index] = packet_data
                
                # Cek apakah semua packet sudah diterima
                if len(client_buffer['packets']) == total_packets:
                    # Rekonstruksi frame
                    frame_data = b''
                    for i in range(total_packets):
                        frame_data += client_buffer['packets'][i]
                    
                    # Decode JPEG
                    try:
                        nparr = np.frombuffer(frame_data, np.uint8)
                        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
                        
                        if frame is not None:
                            # Update latest_frame
                            with self.lock:
                                self.latest_frame = frame.copy()
                            
                            # Log
                            print(f"[FRAME_RX] From {addr}: {frame.shape} (seq: {sequence})")
                    except Exception as e:
                        print(f"[FRAME_RX] Decode error from {addr}: {e}")
                    
                    # Clear packets untuk sequence berikutnya
                    client_buffer['packets'] = {}
                    
        except Exception as e:
            print(f"[FRAME_RX] Error processing frame from {addr}: {e}")
    
    def old_listen_for_clients(self):
        """Old listen_for_clients method - kept for reference (DEPRECATED)"""
        pass
    
    def stop_server(self):
        """Stop server and cleanup resources"""
        print("[SERVER] Stopping server...")
        self.running = False
        
        if self.server_socket:
            self.server_socket.close()
        if self.camera:
            self.camera.release()
        
        print("[SERVER] Server stopped")


# ============================================================================
# CLIENT HELPER CLASS (untuk digunakan di Flutter)
# ============================================================================

class UDPFrameClient:
    """
    Client untuk mengirim frame ke UDP server dalam mode 'client'.
    Digunakan oleh Flutter untuk mengirim frame dan menerima hasil olahan.
    """
    
    def __init__(self, server_host='127.0.0.1', server_port=8888):
        self.server_host = server_host
        self.server_port = server_port
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.server_addr = (server_host, server_port)
        self.sequence_number = 0
        self.max_packet_size = 32768
        self.registered = False
    
    def register(self):
        """Register ke server"""
        try:
            self.client_socket.sendto(b"REGISTER", self.server_addr)
            # Tunggu response (non-blocking)
            self.client_socket.settimeout(2.0)
            try:
                data, _ = self.client_socket.recvfrom(1024)
                if data == b"REGISTERED":
                    self.registered = True
                    print(f"[CLIENT] Registered to {self.server_host}:{self.server_port}")
                    return True
            except socket.timeout:
                print("[CLIENT] Registration timeout")
                return False
        except Exception as e:
            print(f"[CLIENT] Registration error: {e}")
            return False
    
    def unregister(self):
        """Unregister dari server"""
        try:
            self.client_socket.sendto(b"UNREGISTER", self.server_addr)
            self.registered = False
        except:
            pass
    
    def send_frame(self, frame_data):
        """
        Kirim frame ke server.
        frame_data: bytes (JPEG encoded)
        """
        if not self.registered:
            print("[CLIENT] Not registered to server")
            return False
        
        try:
            self.sequence_number = (self.sequence_number + 1) % 65536
            frame_size = len(frame_data)
            
            header_size = 16  # FRAM(4) + sequence(4) + total_packets(4) + packet_index(4)
            payload_size = self.max_packet_size - header_size
            total_packets = math.ceil(frame_size / payload_size)
            
            for packet_index in range(total_packets):
                start_pos = packet_index * payload_size
                end_pos = min(start_pos + payload_size, frame_size)
                
                # Format: FRAM + sequence + total_packets + packet_index + data
                header = b'FRAM' + struct.pack("!III", self.sequence_number, total_packets, packet_index)
                udp_packet = header + frame_data[start_pos:end_pos]
                
                self.client_socket.sendto(udp_packet, self.server_addr)
            
            return True
        except Exception as e:
            print(f"[CLIENT] Send frame error: {e}")
            return False
    
    def send_command(self, command):
        """Kirim command ke server"""
        try:
            self.client_socket.sendto(command.encode('utf-8'), self.server_addr)
            return True
        except Exception as e:
            print(f"[CLIENT] Send command error: {e}")
            return False
    
    def set_glasses(self, glasses_type):
        """Set jenis kacamata"""
        return self.send_command(f"GLASSES:{glasses_type}")
    
    def set_stabilization(self, enable):
        """Enable/disable stabilization"""
        mode = "ON" if enable else "OFF"
        return self.send_command(f"STABILIZE:{mode}")
    
    def receive_frame(self, timeout=1.0):
        """
        Terima frame hasil olahan dari server.
        Return: bytes (JPEG encoded) atau None jika timeout/error
        """
        try:
            self.client_socket.settimeout(timeout)
            
            packets = {}
            current_sequence = None
            total_packets_expected = 0
            
            while len(packets) < total_packets_expected or total_packets_expected == 0:
                try:
                    data, _ = self.client_socket.recvfrom(self.max_packet_size)
                    
                    if len(data) < 16:
                        continue
                    
                    # Parse header
                    frame_marker = data[:4]
                    if frame_marker != b'FRAM':
                        continue
                    
                    sequence = struct.unpack("!I", data[4:8])[0]
                    total_packets = struct.unpack("!I", data[8:12])[0]
                    packet_index = struct.unpack("!I", data[12:16])[0]
                    packet_data = data[16:]
                    
                    # Jika sequence baru, reset
                    if current_sequence is None or sequence != current_sequence:
                        if current_sequence is not None and len(packets) == total_packets_expected:
                            # Selesai dengan sequence sebelumnya
                            break
                        current_sequence = sequence
                        total_packets_expected = total_packets
                        packets = {}
                    
                    packets[packet_index] = packet_data
                    
                except socket.timeout:
                    if len(packets) == total_packets_expected and total_packets_expected > 0:
                        break
                    raise
            
            # Rekonstruksi frame
            if len(packets) == total_packets_expected:
                frame_data = b''
                for i in range(total_packets_expected):
                    frame_data += packets[i]
                return frame_data
            else:
                return None
        
        except socket.timeout:
            return None
        except Exception as e:
            print(f"[CLIENT] Receive frame error: {e}")
            return None
    
    def close(self):
        """Close connection"""
        self.unregister()
        self.client_socket.close()


if __name__ == "__main__":
    import sys
    
    print("=== UDP Webcam Server with Virtual Try-On (Stable - Bidirectional) ===")
    
    # Parse command line arguments
    mode = 'client'  # Default mode sekarang adalah 'client' (terima dari Flutter)
    host = '0.0.0.0'  # Default: listen di semua interfaces (bukan hanya localhost)
    port = 8888
    
    if len(sys.argv) > 1:
        mode = sys.argv[1].lower()
    if len(sys.argv) > 2:
        host = sys.argv[2]
    if len(sys.argv) > 3:
        port = int(sys.argv[3])
    
    if mode not in ['camera', 'client']:
        print(f"Usage: python udp_webcam_server_tryon_stable.py [mode] [host] [port]")
        print(f"  mode: 'camera' (gunakan kamera lokal) atau 'client' (terima dari Flutter)")
        print(f"  host: default 0.0.0.0 (listen di semua interfaces)")
        print(f"  port: default 8888")
        print()
        print(f"Examples:")
        print(f"  python udp_webcam_server_tryon_stable.py")
        print(f"  python udp_webcam_server_tryon_stable.py camera")
        print(f"  python udp_webcam_server_tryon_stable.py client 0.0.0.0 8888")
        sys.exit(1)
    
    print(f"Starting server in '{mode}' mode...")
    print(f"Listen on {host}:{port}")
    print()
    
    server = UDPWebcamServerStable(host=host, port=port, mode=mode)
    server.start_server()
