import 'package:flutter/material.dart';

import '../theme/app_theme.dart';
import '../widgets/app_widgets.dart';

class AboutScreen extends StatelessWidget {
  const AboutScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('About')),
        body: AppPageFrame(
          child: ListView(
            children: [
              AppPanel(
                padding: const EdgeInsets.all(28),
                child: Column(
                  children: [
                    const BrandMark(size: 76),
                    const SizedBox(height: 20),
                    Text(
                      'Citizen Traffic Report',
                      style: Theme.of(context).textTheme.headlineMedium,
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 8),
                    const Text(
                      'A citizen reporting interface for safer, more accountable roads.',
                      textAlign: TextAlign.center,
                    ),
                    const SizedBox(height: 24),
                    const Divider(),
                    const ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading:
                          Icon(Icons.info_outline, color: AppColors.orange),
                      title: Text('Application'),
                      subtitle: Text(
                          'AI-Based Smart Traffic Violation Reporting, Detection and RTO Decision Support System'),
                    ),
                    const ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading: Icon(Icons.verified_outlined,
                          color: AppColors.orange),
                      title: Text('Version'),
                      subtitle: Text('1.0.0'),
                    ),
                    const ListTile(
                      contentPadding: EdgeInsets.zero,
                      leading:
                          Icon(Icons.policy_outlined, color: AppColors.orange),
                      title: Text('Purpose'),
                      subtitle: Text(
                        'Capture citizen-submitted traffic reports and supporting evidence for review.',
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
