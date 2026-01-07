import 'package:flutter/material.dart';
import 'package:heroicons/heroicons.dart';
import 'package:page_transition/page_transition.dart';
import 'package:vtoeg/pages/try_on_page.dart';
import 'package:vtoeg/utils/theme_util.dart';

class WelcomePage extends StatelessWidget {
  const WelcomePage({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: backgroundColor,
      body: SafeArea(
        child: SingleChildScrollView(
          padding: EdgeInsets.all(defaultPadding),
          child: Column(
            children: [
              Center(
                child: Container(
                  padding: EdgeInsets.all(defaultPadding - 10),
                  decoration: BoxDecoration(
                    color: white,
                    borderRadius: BorderRadius.circular(defaultPadding),
                  ),
                  child: Row(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Container(
                        padding: EdgeInsets.all(defaultPadding - 15),
                        decoration: BoxDecoration(
                          color: secondaryColor,
                          shape: BoxShape.circle,
                        ),
                        child: HeroIcon(HeroIcons.cube, color: primaryColor),
                      ),
                      SizedBox(width: defaultPadding - 10),
                      Text(
                        'VTO Eyeglasses',
                        style: primaryTextStyle.copyWith(
                          fontSize: 16,
                          fontWeight: bold,
                        ),
                      ),
                    ],
                  ),
                ),
              ),
              SizedBox(height: defaultPadding),
              Stack(
                children: [
                  ClipRRect(
                    borderRadius: BorderRadius.circular(defaultBorderRadius),
                    child: Container(
                      decoration: BoxDecoration(
                        boxShadow: [
                          BoxShadow(
                            color: primaryColor,
                            offset: Offset(0, 10),
                            blurRadius: 1,
                          ),
                        ],
                      ),
                      child: Image.asset(
                        'assets/jpg/model.jpg',
                        height: height(context) * 0.5,
                        width: double.maxFinite,
                        fit: BoxFit.cover,
                      ),
                    ),
                  ),
                  Positioned(
                    left: defaultPadding,
                    bottom: defaultPadding,
                    child: Container(
                      padding: EdgeInsets.all(defaultPadding - 15),
                      decoration: BoxDecoration(
                        color: white,
                        borderRadius: BorderRadius.circular(
                          defaultPadding - 10,
                        ),
                      ),
                      child: Row(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          HeroIcon(HeroIcons.sparkles, color: primaryColor),
                          SizedBox(width: defaultPadding - 15),
                          Text('AI Fitting', style: primaryTextStyle),
                        ],
                      ),
                    ),
                  ),
                ],
              ),
              SizedBox(height: defaultPadding),
              RichText(
                textAlign: TextAlign.center,
                text: TextSpan(
                  text: 'Optik Virtual di ',
                  style: primaryTextStyle.copyWith(
                    fontWeight: bold,
                    fontSize: 20,
                  ),
                  children: [
                    TextSpan(
                      text: 'Saku Anda\n',
                      style: primaryTextStyle.copyWith(
                        fontWeight: bold,
                        fontSize: 20,
                        color: primaryColor,
                      ),
                    ),
                    TextSpan(
                      text:
                          'Jelajahi koleksi terbaru dan coba langsung di wajah Anda menggunakan kamera.',
                      style: primaryTextStyle.copyWith(
                        fontSize: 14,
                        color: Colors.grey,
                      ),
                    ),
                  ],
                ),
              ),
              SizedBox(height: defaultPadding),
              SizedBox(
                height: 55,
                width: double.maxFinite,
                child: ElevatedButton(
                  style: ElevatedButton.styleFrom(
                    shape: RoundedRectangleBorder(
                      borderRadius: BorderRadius.circular(defaultBorderRadius),
                    ),
                    backgroundColor: primaryColor,
                  ),
                  onPressed: () {
                    Navigator.of(context).push(
                      PageTransition(
                        type: PageTransitionType.rightToLeft,
                        child: TryOnPage(),
                      ),
                    );
                  },
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.center,
                    children: [
                      Text('Coba Sekarang', style: secondaryTextStyle),
                      SizedBox(width: defaultPadding - 10),
                      HeroIcon(HeroIcons.chevronRight, color: white),
                    ],
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
