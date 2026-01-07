import 'dart:typed_data';
import 'dart:io';
import 'dart:async';
import 'dart:math';

/// Callback untuk menerima frame baru
typedef FrameCallback = void Function(Uint8List frameData);

/// UDP Client untuk menerima frame dari Python server
class UDPFrameReceiver {
  final String serverHost;
  final int serverPort;
  final FrameCallback? onFrameReceived;
  final void Function(String)? onStatusChanged;
  final void Function(String)? onError;

  RawDatagramSocket? _socket;
  bool _isConnected = false;
  int _frameCount = 0;
  int _droppedFrames = 0;
  int _sentFrames = 0;

  // Buffer untuk reassemble UDP packets
  final Map<int, Map<int, Uint8List>> _frameBuffers = {};
  int _outgoingSequence = Random().nextInt(65536);
  static const int _maxPacketSize = 32768;
  static const int _headerSize = 16;

  // Stats
  DateTime? _connectionTime;

  UDPFrameReceiver({
    required this.serverHost,
    required this.serverPort,
    this.onFrameReceived,
    this.onStatusChanged,
    this.onError,
  });

  /// Cek apakah sudah connected
  bool get isConnected => _isConnected;

  /// Get jumlah frame yang sudah diterima
  int get frameCount => _frameCount;

  /// Get jumlah frame yang dropped/hilang
  int get droppedFrames => _droppedFrames;

  /// Get jumlah frame yang dikirim ke server
  int get sentFrames => _sentFrames;

  /// Get connection uptime
  Duration? get uptime {
    if (_connectionTime == null) return null;
    return DateTime.now().difference(_connectionTime!);
  }

  /// Inisialisasi koneksi dan register ke server
  Future<bool> connect() async {
    try {
      _updateStatus('Initializing...');

      // Buka UDP socket
      _socket = await RawDatagramSocket.bind(InternetAddress.anyIPv4, 0);
      _socket!.broadcastEnabled = true;

      // Register ke server
      final registerData = 'REGISTER'.codeUnits;
      _socket!.send(registerData, InternetAddress(serverHost), serverPort);

      _connectionTime = DateTime.now();
      _frameCount = 0;
      _droppedFrames = 0;
      _isConnected = true;

      _updateStatus('Connected to $serverHost:$serverPort');

      // Mulai listen untuk menerima frame
      _listenForFrames();

      return true;
    } catch (e) {
      _updateError('Connection Error: $e');
      return false;
    }
  }

  /// Disconnect dari server
  Future<void> disconnect() async {
    try {
      if (_isConnected) {
        final unregisterData = 'UNREGISTER'.codeUnits;
        _socket?.send(unregisterData, InternetAddress(serverHost), serverPort);
      }

      _socket?.close();
      _isConnected = false;
      _connectionTime = null;
      _updateStatus('Disconnected');
    } catch (e) {
      _updateError('Disconnect Error: $e');
    }
  }

  /// Listen untuk frame dari server
  void _listenForFrames() {
    _socket!.listen(
      (RawSocketEvent event) {
        if (event == RawSocketEvent.read) {
          _processIncomingData();
        }
      },
      onError: (error) {
        _updateError('Socket error: $error');
      },
      onDone: () {
        _isConnected = false;
        _updateStatus('Socket closed');
      },
    );
  }

  /// Proses data yang datang dari socket
  void _processIncomingData() {
    try {
      final datagram = _socket!.receive();
      if (datagram == null) return;

      final data = datagram.data;

      // Validasi ukuran minimum
      if (data.length < 16) return;

      // Check magic marker
      if (String.fromCharCodes(data.sublist(0, 4)) != 'FRAM') {
        return;
      }

      // Parse header: FRAM(4) + sequence(4) + total_packets(4) + packet_index(4)
      final sequence = _bytesToInt(data.sublist(4, 8));
      final totalPackets = _bytesToInt(data.sublist(8, 12));
      final packetIndex = _bytesToInt(data.sublist(12, 16));
      final packetData = data.sublist(16);

      // Validasi
      if (packetIndex >= totalPackets) return;

      // Inisialisasi buffer untuk sequence ini jika belum ada
      if (!_frameBuffers.containsKey(sequence)) {
        _frameBuffers[sequence] = {};
      }

      final frameBuffer = _frameBuffers[sequence]!;

      // Jangan proses packet yang sudah ada (duplicate)
      if (frameBuffer.containsKey(packetIndex)) {
        return;
      }

      frameBuffer[packetIndex] = Uint8List.fromList(packetData);

      // Cek apakah semua packet sudah terkumpul
      if (frameBuffer.length == totalPackets) {
        _reassembleFrame(sequence, totalPackets);
      }
    } catch (e) {
      _updateError('Frame processing error: $e');
      _droppedFrames++;
    }
  }

  /// Reassemble frame dari packets
  void _reassembleFrame(int sequence, int totalPackets) {
    try {
      final frameBuffer = _frameBuffers[sequence]!;

      // Concatenate semua packets dalam urutan
      final frameDataList = <int>[];
      for (int i = 0; i < totalPackets; i++) {
        if (!frameBuffer.containsKey(i)) {
          // Ada packet yang hilang
          throw Exception('Missing packet $i in frame $sequence');
        }
        frameDataList.addAll(frameBuffer[i]!);
      }

      final frameData = Uint8List.fromList(frameDataList);
      _frameCount++;

      // Callback ke listener
      onFrameReceived?.call(frameData);

      // Hapus buffer untuk frame ini
      _frameBuffers.remove(sequence);
    } catch (e) {
      _updateError('Frame reassembly error: $e');
      _droppedFrames++;
      _frameBuffers.remove(sequence);
    }
  }

  /// Send frame ke server (untuk mode 'client')
  Future<bool> sendFrame(Uint8List jpegData) async {
    try {
      if (!_isConnected) {
        _updateError('Not connected');
        return false;
      }

      _outgoingSequence = (_outgoingSequence + 1) % 65536;
      final frameSize = jpegData.length;
      final payloadSize = _maxPacketSize - _headerSize;
      final totalPackets = (frameSize / payloadSize).ceil();

      for (int packetIndex = 0; packetIndex < totalPackets; packetIndex++) {
        final start = packetIndex * payloadSize;
        final end = min(start + payloadSize, frameSize);
        final packetPayload = jpegData.sublist(start, end);

        // Build header: FRAM(4) + sequence(4) + total_packets(4) + packet_index(4)
        final header = Uint8List(_headerSize);
        header[0] = 70; // 'F'
        header[1] = 82; // 'R'
        header[2] = 65; // 'A'
        header[3] = 77; // 'M'
        _intToBytes(header, 4, _outgoingSequence);
        _intToBytes(header, 8, totalPackets);
        _intToBytes(header, 12, packetIndex);

        // Combine header + payload
        final packet = Uint8List(_headerSize + packetPayload.length);
        packet.setRange(0, _headerSize, header);
        packet.setRange(
          _headerSize,
          _headerSize + packetPayload.length,
          packetPayload,
        );

        _socket!.send(packet, InternetAddress(serverHost), serverPort);
      }

      _sentFrames++;
      return true;
    } catch (e) {
      _updateError('Send frame error: $e');
      return false;
    }
  }

  /// Send command ke server
  Future<bool> sendCommand(String command) async {
    try {
      if (!_isConnected) {
        _updateError('Not connected');
        return false;
      }

      final commandData = command.codeUnits;
      _socket!.send(commandData, InternetAddress(serverHost), serverPort);
      return true;
    } catch (e) {
      _updateError('Send command error: $e');
      return false;
    }
  }

  /// Set glasses type
  Future<bool> setGlasses(String glassesType) =>
      sendCommand('GLASSES:$glassesType');

  /// Set stabilization mode
  Future<bool> setStabilization(bool enable) =>
      sendCommand('STABILIZE:${enable ? 'ON' : 'OFF'}');

  /// Helper: convert 4 bytes (big-endian) ke integer
  static int _bytesToInt(Uint8List bytes) {
    return (bytes[0] << 24) | (bytes[1] << 16) | (bytes[2] << 8) | bytes[3];
  }

  /// Helper: write integer ke 4 bytes (big-endian)
  static void _intToBytes(Uint8List bytes, int offset, int value) {
    bytes[offset] = (value >> 24) & 0xFF;
    bytes[offset + 1] = (value >> 16) & 0xFF;
    bytes[offset + 2] = (value >> 8) & 0xFF;
    bytes[offset + 3] = value & 0xFF;
  }

  /// Helper: update status
  void _updateStatus(String status) {
    onStatusChanged?.call(status);
  }

  /// Helper: update error
  void _updateError(String error) {
    onError?.call(error);
  }

  /// Reset statistics
  void resetStats() {
    _frameCount = 0;
    _droppedFrames = 0;
    _sentFrames = 0;
  }

  /// Get formatted stats
  String getStats() {
    final uptime = this.uptime;
    final uptimeStr = uptime != null ? '${uptime.inSeconds}s' : 'N/A';

    return 'Rcv: $_frameCount | Sent: $_sentFrames | Drop: $_droppedFrames | Time: $uptimeStr';
  }
}
