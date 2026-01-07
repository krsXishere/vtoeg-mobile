import 'package:flutter/material.dart';
import 'package:heroicons/heroicons.dart';
import 'package:provider/provider.dart';
import 'package:vtoeg/pages/welcome_page.dart';
import 'package:vtoeg/providers/frame_provider.dart';

void main() {
  runApp(const Vtoeg());
}

class Vtoeg extends StatelessWidget {
  const Vtoeg({super.key});

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (context) => FrameProvider(),)
      ],
      child: Builder(
        builder: (context) {
          return const MaterialApp(
            debugShowCheckedModeBanner: false,
            home: HeroIconTheme(
              style: HeroIconStyle.solid,
              child: WelcomePage(),
            ),
          );
        }
      ),
    );
  }
}