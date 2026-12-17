import 'package:flutter/material.dart';

import '../theme/app_theme.dart';
import '../widgets/app_widgets.dart';

class TrafficSafetyScreen extends StatelessWidget {
  const TrafficSafetyScreen({super.key});

  static const _tips = [
    (
      Icons.sports_motorsports_rounded,
      'Wear a certified helmet',
      'A properly fastened helmet helps protect you on every ride. Make it a habit for every passenger too.',
    ),
    (
      Icons.airline_seat_recline_extra_rounded,
      'Buckle up on every trip',
      'Seat belts reduce the risk of serious injury. Ensure every passenger is secured before moving.',
    ),
    (
      Icons.traffic_rounded,
      'Respect signals and signs',
      'Slow down near intersections, follow signal lights and give pedestrians the right of way.',
    ),
    (
      Icons.phonelink_erase_rounded,
      'Keep your focus on the road',
      'Put your phone away while driving. If you need to make a call, stop safely first.',
    ),
    (
      Icons.speed_rounded,
      'Drive at a safe speed',
      'Adjust speed to road conditions, traffic, weather and visibility—not just the posted limit.',
    ),
    (
      Icons.visibility_rounded,
      'Stay visible and predictable',
      'Use indicators early, check blind spots and leave enough space between vehicles.',
    ),
  ];

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Traffic Safety Guide')),
        body: AppPageFrame(
          child: ListView(
            children: [
              _GuideHero(),
              const SizedBox(height: 28),
              const SectionHeader(
                title: 'Small choices. Safer roads.',
                subtitle: 'A quick checklist for every journey.',
              ),
              const SizedBox(height: 14),
              LayoutBuilder(
                builder: (context, constraints) {
                  final columns = constraints.maxWidth > 760 ? 2 : 1;
                  return Wrap(
                    spacing: 14,
                    runSpacing: 14,
                    children: _tips.map((tip) {
                      final width =
                          (constraints.maxWidth - (columns - 1) * 14) / columns;
                      return SizedBox(
                        width: width,
                        child: AppPanel(
                          child: Row(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Container(
                                width: 46,
                                height: 46,
                                decoration: BoxDecoration(
                                  color: AppColors.sky.withValues(alpha: .13),
                                  borderRadius: BorderRadius.circular(15),
                                ),
                                child: Icon(tip.$1, color: AppColors.orange),
                              ),
                              const SizedBox(width: 14),
                              Expanded(
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(tip.$2,
                                        style: Theme.of(context)
                                            .textTheme
                                            .titleMedium),
                                    const SizedBox(height: 6),
                                    Text(tip.$3),
                                  ],
                                ),
                              ),
                            ],
                          ),
                        ),
                      );
                    }).toList(),
                  );
                },
              ),
              const SizedBox(height: 24),
              const AppPanel(
                child: Row(
                  children: [
                    Icon(Icons.favorite_rounded, color: AppColors.orange),
                    SizedBox(width: 12),
                    Expanded(
                      child: Text(
                        'Look out for one another. A little patience can make every road safer.',
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      );
}

class _GuideHero extends StatelessWidget {
  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(28),
        decoration: BoxDecoration(
          gradient: const LinearGradient(
            colors: [AppColors.navy, Color(0xFF21415A), AppColors.sky],
            begin: Alignment.centerLeft,
            end: Alignment.bottomRight,
          ),
          borderRadius: BorderRadius.circular(26),
        ),
        child: Row(
          children: [
            const Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'SAFETY FIRST',
                    style: TextStyle(
                      color: Color(0xFFBDEBFF),
                      fontSize: 12,
                      fontWeight: FontWeight.w800,
                      letterSpacing: 1.6,
                    ),
                  ),
                  SizedBox(height: 10),
                  Text(
                    'Make every\njourney count.',
                    style: TextStyle(
                      color: Colors.white,
                      fontSize: 28,
                      height: 1.1,
                      fontWeight: FontWeight.w800,
                    ),
                  ),
                  SizedBox(height: 10),
                  Text(
                    'Safer habits protect everyone on the road.',
                    style: TextStyle(color: Colors.white70),
                  ),
                ],
              ),
            ),
            const SizedBox(width: 16),
            Container(
              height: 96,
              width: 96,
              decoration: BoxDecoration(
                color: Colors.white.withValues(alpha: .12),
                borderRadius: BorderRadius.circular(28),
              ),
              child: const Icon(
                Icons.directions_car_filled_rounded,
                size: 52,
                color: Colors.white,
              ),
            ),
          ],
        ),
      );
}
