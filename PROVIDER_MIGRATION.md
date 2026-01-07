# Provider State Management Migration

## Ringkasan Perubahan

Aplikasi TryOnPage telah dimigrasikan dari `StatefulWidget` ke menggunakan **Provider State Management** untuk meningkatkan performa dan maintainability.

## File yang Berubah

### 1. **frame_provider.dart** (Baru - Penuh)

- **Lokasi**: `lib/providers/frame_provider.dart`
- **Isi**: `FrameProvider` yang mengelola semua state terkait:
  - Camera initialization dan control
  - UDP frame receiving
  - Frame data storage
  - Connection status
  - Error handling

#### State yang Dikelola:

```dart
// Camera
- _cameraController
- _cameras
- _cameraInitialized
- _isCapturingFrames

// UDP Client
- _frameReceiver
- _currentFrame
- _status
- _stats
```

#### Methods Publik:

- `initializeCameras()` - Inisialisasi kamera
- `setupCamera()` - Setup camera controller
- `connect()` - Connect ke server
- `startCapture()` - Mulai streaming frame
- `stopCapture()` - Stop streaming
- `disconnect()` - Disconnect dari server
- `dispose()` - Cleanup resources

#### Getters Publik:

- `cameraController`, `cameras`, `cameraInitialized`
- `currentFrame`, `status`, `stats`
- `isConnected`, `frameReceiver`

---

### 2. **try_on_page.dart** (Disederhanakan)

- **Lokasi**: `lib/pages/try_on_page.dart`
- **Dari**: 449 lines (dengan banyak state management)
- **Ke**: 150 lines (hanya UI)
- **Perubahan**:
  - ✅ Dihapus: Semua private state variables
  - ✅ Dihapus: Semua private methods (moved to provider)
  - ✅ Ditambah: `Consumer<FrameProvider>` untuk reactive UI
  - ✅ Ditambah: `context.read<FrameProvider>()` untuk trigger actions
  - ✅ Simplified: Build method hanya fokus UI

#### UI Structure:

```
Scaffold
├── AppBar
└── SafeArea > Column
    ├── Status Bar (Green/Red dengan status & stats)
    ├── Frame Display (Image.memory atau placeholder)
    └── Control Buttons (Connect/Disconnect)
```

#### Consumer Pattern:

```dart
Consumer<FrameProvider>(
  builder: (context, frameProvider, _) {
    // Access: frameProvider.status, frameProvider.currentFrame, etc
  }
)
```

---

### 3. **main.dart** (Tidak Berubah)

- **Lokasi**: `lib/main.dart`
- **Status**: ✅ Sudah menggunakan MultiProvider dengan FrameProvider
- **Tidak perlu di-update**: Sudah sempurna

---

## Keuntungan Migrasi

### Performance 🚀

1. **Reduced setState() Calls**: Provider hanya rebuild widgets yang benar-benar berubah
2. **Efficient Rebuilds**: Consumer hanya subscribe ke perubahan yang relevan
3. **Memory Efficient**: State disentralisasi, tidak duplikasi

### Code Quality 📝

1. **Separation of Concerns**: State logic terpisah dari UI
2. **Reusability**: Provider bisa digunakan di multiple screens
3. **Testability**: Provider mudah di-test tanpa UI
4. **Maintainability**: Lebih mudah di-track dan di-debug

### Architecture 🏗️

```
┌─────────────────────────────────────┐
│         TryOnPage (UI Only)         │
│  - initState: call provider methods  │
│  - build: Consumer with reactive UI  │
│  - dispose: cleanup via provider     │
└──────────────┬──────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│  FrameProvider (State Management)   │
│  - _cameraController                │
│  - _frameReceiver                   │
│  - All logic for camera & network   │
│  - notifyListeners() untuk updates  │
└─────────────────────────────────────┘
               │
               ▼
┌─────────────────────────────────────┐
│   Services (Reusable)               │
│  - UDPFrameReceiver                 │
│  - Camera functionality             │
└─────────────────────────────────────┘
```

---

## Perbandingan Before & After

### Before (StatefulWidget)

```dart
class _TryOnPageState extends State<TryOnPage> {
  // 30+ lines of state variables
  CameraController? _cameraController;
  List<CameraDescription>? _cameras;
  bool _cameraInitialized = false;
  // ... many more ...

  // 20+ methods for business logic
  Future<void> _setupCamera() async { ... }
  Future<void> _connect() async { ... }
  // ... many more ...

  @override
  Widget build(BuildContext context) {
    // setState() calls scattered throughout
  }
}
```

### After (Consumer + Provider)

```dart
class _TryOnPageState extends State<TryOnPage> {
  @override
  void initState() {
    // Minimal setup
    context.read<FrameProvider>().initializeCameras();
  }

  @override
  Widget build(BuildContext context) {
    return Consumer<FrameProvider>(
      builder: (context, frameProvider, _) {
        // Clean, declarative UI
        return Column(
          children: [
            // frameProvider.status, .currentFrame, etc
          ]
        );
      }
    );
  }
}
```

---

## Menggunakan Provider di Widget Lain

Jika ingin mengakses FrameProvider di screen/widget lain:

### Dengan Consumer (untuk reactive UI)

```dart
Consumer<FrameProvider>(
  builder: (context, frameProvider, _) {
    return Text(frameProvider.status);
  }
)
```

### Dengan context.read (untuk one-time access)

```dart
ElevatedButton(
  onPressed: () {
    context.read<FrameProvider>().connect();
  },
  child: const Text('Connect')
)
```

### Dengan context.watch (untuk watch specific value)

```dart
final status = context.watch<FrameProvider>().status;
```

---

## Testing & Debugging

### Untuk Debug Provider State

```dart
// Di console bisa check status
final provider = context.read<FrameProvider>();
print('Camera Initialized: ${provider.cameraInitialized}');
print('Connected: ${provider.isConnected}');
print('Status: ${provider.status}');
```

### Untuk Test Provider

```dart
test('FrameProvider initialization', () {
  final provider = FrameProvider();
  expect(provider.status, 'Disconnected');
  expect(provider.isConnected, false);
});
```

---

## Migrasi Selesai ✅

Aplikasi sekarang menggunakan Provider untuk state management yang lebih optimal dan clean architecture!
