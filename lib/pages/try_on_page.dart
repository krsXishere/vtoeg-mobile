import 'package:flutter/material.dart';
import 'package:provider/provider.dart';
import 'package:vtoeg/utils/theme_util.dart';
import '../providers/frame_provider.dart';

class TryOnPage extends StatefulWidget {
  const TryOnPage({super.key});

  @override
  State<TryOnPage> createState() => _TryOnPageState();
}

class _TryOnPageState extends State<TryOnPage> {
  bool _showControls = true;
  String _selectedGlasses = 'browline'; // Default selected
  FrameProvider? _frameProvider;

  @override
  void initState() {
    super.initState();
    // Initialize cameras saat widget mounted
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (mounted && _frameProvider != null) {
        _frameProvider!.initializeCameras();
      }
    });
  }

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    // Save provider reference untuk dispose yang aman
    _frameProvider = context.read<FrameProvider>();
  }

  @override
  void dispose() {
    // Gunakan saved reference, bukan context.read
    _frameProvider?.dispose();
    super.dispose();
  }

  void _selectGlasses(String glassesType, FrameProvider provider) {
    setState(() {
      _selectedGlasses = glassesType;
    });
    provider.changeGlassesType(glassesType);
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Consumer<FrameProvider>(
          builder: (context, frameProvider, _) {
            return GestureDetector(
              onTap: () {
                setState(() {
                  _showControls = !_showControls;
                });
              },
              child: Stack(
                children: [
                  // Full screen frame display
                  Positioned.fill(
                    child: Container(
                      color: Colors.black,
                      child: frameProvider.currentFrame != null
                          ? Image.memory(
                              frameProvider.currentFrame!,
                              gaplessPlayback: true,
                              fit: BoxFit.cover,
                              width: double.infinity,
                              height: double.infinity,
                            )
                          : Column(
                              mainAxisAlignment: MainAxisAlignment.center,
                              children: [
                                Icon(
                                  Icons.videocam_off,
                                  size: 64,
                                  color: Colors.grey[600],
                                ),
                                const SizedBox(height: 16),
                                Text(
                                  frameProvider.isConnected
                                      ? 'Waiting for processed frames...'
                                      : 'Tap to show controls',
                                  style: TextStyle(color: Colors.grey[600]),
                                ),
                                if (!frameProvider.cameraInitialized)
                                  Padding(
                                    padding: const EdgeInsets.only(top: 16),
                                    child: Text(
                                      'Initializing camera...',
                                      style: TextStyle(
                                        fontSize: 12,
                                        color: Colors.grey[500],
                                      ),
                                    ),
                                  ),
                              ],
                            ),
                    ),
                  ),

                  // Overlay controls (bottom)
                  AnimatedPositioned(
                    duration: const Duration(milliseconds: 300),
                    bottom: _showControls ? 0 : -180,
                    left: 0,
                    right: 0,
                    child: Container(
                      decoration: BoxDecoration(
                        gradient: LinearGradient(
                          begin: Alignment.bottomCenter,
                          end: Alignment.topCenter,
                          colors: [
                            Colors.black.withValues(alpha: 0.9),
                            Colors.black.withValues(alpha: 0.6),
                            Colors.transparent,
                          ],
                        ),
                      ),
                      padding: EdgeInsets.all(defaultPadding),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          // Glasses selector
                          Row(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: [
                              GestureDetector(
                                onTap: () =>
                                    _selectGlasses('browline', frameProvider),
                                child: Column(
                                  children: [
                                    Container(
                                      height: 50,
                                      width: 50,
                                      decoration: BoxDecoration(
                                        color: secondaryColor,
                                        shape: BoxShape.circle,
                                        border: Border.all(
                                          color: _selectedGlasses == 'browline'
                                              ? primaryColor
                                              : Colors.transparent,
                                          width: _selectedGlasses == 'browline'
                                              ? 3
                                              : 0,
                                        ),
                                      ),
                                      child: Image.asset(
                                        'assets/png/browline.png',
                                      ),
                                    ),
                                    SizedBox(height: defaultPadding - 10),
                                    Text(
                                      'Browline',
                                      style: secondaryTextStyle.copyWith(
                                        fontWeight:
                                            _selectedGlasses == 'browline'
                                            ? FontWeight.bold
                                            : FontWeight.normal,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                              SizedBox(width: defaultPadding),
                              GestureDetector(
                                onTap: () =>
                                    _selectGlasses('cat-eye', frameProvider),
                                child: Column(
                                  children: [
                                    Container(
                                      height: 50,
                                      width: 50,
                                      decoration: BoxDecoration(
                                        color: secondaryColor,
                                        shape: BoxShape.circle,
                                        border: Border.all(
                                          color: _selectedGlasses == 'cat-eye'
                                              ? primaryColor
                                              : Colors.transparent,
                                          width: _selectedGlasses == 'cat-eye'
                                              ? 3
                                              : 0,
                                        ),
                                      ),
                                      child: Image.asset(
                                        'assets/png/cat-eye.png',
                                      ),
                                    ),
                                    SizedBox(height: defaultPadding - 10),
                                    Text(
                                      'Cat Eye',
                                      style: secondaryTextStyle.copyWith(
                                        fontWeight:
                                            _selectedGlasses == 'cat-eye'
                                            ? FontWeight.bold
                                            : FontWeight.normal,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                              SizedBox(width: defaultPadding),
                              GestureDetector(
                                onTap: () =>
                                    _selectGlasses('round', frameProvider),
                                child: Column(
                                  children: [
                                    Container(
                                      height: 50,
                                      width: 50,
                                      decoration: BoxDecoration(
                                        color: secondaryColor,
                                        shape: BoxShape.circle,
                                        border: Border.all(
                                          color: _selectedGlasses == 'round'
                                              ? primaryColor
                                              : Colors.transparent,
                                          width: _selectedGlasses == 'round'
                                              ? 3
                                              : 0,
                                        ),
                                      ),
                                      child: Image.asset(
                                        'assets/png/round.png',
                                      ),
                                    ),
                                    SizedBox(height: defaultPadding - 10),
                                    Text(
                                      'Round',
                                      style: secondaryTextStyle.copyWith(
                                        fontWeight: _selectedGlasses == 'round'
                                            ? FontWeight.bold
                                            : FontWeight.normal,
                                      ),
                                    ),
                                  ],
                                ),
                              ),
                            ],
                          ),
                          SizedBox(height: defaultPadding),
                          SizedBox(
                            height: 55,
                            width: double.maxFinite,
                            child: ElevatedButton.icon(
                              style: ElevatedButton.styleFrom(
                                shape: RoundedRectangleBorder(
                                  borderRadius: BorderRadius.circular(
                                    defaultBorderRadius,
                                  ),
                                ),
                                backgroundColor: primaryColor,
                              ),
                              onPressed: frameProvider.isConnected
                                  ? () => frameProvider.disconnect()
                                  : () => frameProvider.connect(),
                              icon: frameProvider.isConnected
                                  ? Icon(Icons.stop, color: secondaryColor)
                                  : Icon(Icons.videocam, color: secondaryColor),
                              label: frameProvider.isConnected
                                  ? Text(
                                      'Berhenti Terapkan',
                                      style: secondaryTextStyle,
                                    )
                                  : Text(
                                      'Terapkan Sekarang',
                                      style: secondaryTextStyle,
                                    ),
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),

                  // Top status bar (minimal)
                  if (_showControls)
                    Positioned(
                      top: 0,
                      left: 0,
                      right: 0,
                      child: Container(
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            begin: Alignment.topCenter,
                            end: Alignment.bottomCenter,
                            colors: [
                              Colors.black.withValues(alpha: 0.9),
                              Colors.black.withValues(alpha: 0.6),
                              Colors.transparent,
                            ],
                          ),
                        ),
                        padding: const EdgeInsets.all(12),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Status: ${frameProvider.status}',
                              style: TextStyle(
                                color: frameProvider.isConnected
                                    ? Colors.green[400]
                                    : Colors.red[400],
                                fontWeight: FontWeight.bold,
                                fontSize: 12,
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              frameProvider.stats,
                              style: TextStyle(
                                fontSize: 10,
                                color: frameProvider.isConnected
                                    ? Colors.green[300]
                                    : Colors.red[300],
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),

                  // Tap hint (appears when not showing controls)
                  if (!_showControls)
                    Positioned(
                      top: 16,
                      right: 16,
                      child: Container(
                        padding: const EdgeInsets.symmetric(
                          horizontal: 12,
                          vertical: 6,
                        ),
                        decoration: BoxDecoration(
                          color: Colors.black.withValues(alpha: 0.7),
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Text(
                          'Tap to show controls',
                          style: TextStyle(
                            color: Colors.grey[400],
                            fontSize: 11,
                          ),
                        ),
                      ),
                    ),
                ],
              ),
            );
          },
        ),
      ),
    );
  }
}
