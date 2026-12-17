import 'package:flutter/material.dart';

import '../widgets/app_widgets.dart';

class HelpSupportScreen extends StatelessWidget {
  const HelpSupportScreen({super.key});

  static const _questions = [
    (
      'How do I submit a report?',
      'Choose Report from the navigation, enter the violation details, fetch the location, attach evidence if available, then submit.',
    ),
    (
      'Can I submit without evidence?',
      'Evidence upload is optional in the current reporting flow. If you attach a file, wait for the upload to finish before leaving the screen.',
    ),
    (
      'Where can I track my report?',
      'Open My Reports to refresh your submissions. Select a report to view its latest status and recorded details.',
    ),
    (
      'Why is location required?',
      'Coordinates help authorities understand where the reported incident occurred. Enable location services and grant permission to continue.',
    ),
    (
      'How do I update my profile?',
      'Open Profile, edit the available citizen information, then select Save changes.',
    ),
  ];

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Help & Support')),
        body: AppPageFrame(
          child: ListView(
            children: [
              const AppPanel(
                child: Row(
                  children: [
                    Icon(Icons.support_agent_rounded, size: 42),
                    SizedBox(width: 16),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('How can we help?',
                              style: TextStyle(
                                  fontSize: 19, fontWeight: FontWeight.w700)),
                          SizedBox(height: 5),
                          Text(
                            'Quick answers to common reporting questions.',
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 22),
              const SectionHeader(title: 'Frequently asked questions'),
              const SizedBox(height: 10),
              ..._questions.map(
                (question) => Card(
                  margin: const EdgeInsets.only(bottom: 10),
                  child: ExpansionTile(
                    leading: const Icon(Icons.help_outline_rounded),
                    title: Text(
                      question.$1,
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    childrenPadding: const EdgeInsets.fromLTRB(20, 0, 20, 18),
                    children: [
                      Align(
                        alignment: Alignment.centerLeft,
                        child: Text(question.$2),
                      ),
                    ],
                  ),
                ),
              ),
              const SizedBox(height: 12),
              const Text(
                'No support phone number or email is configured in this app.',
                textAlign: TextAlign.center,
              ),
            ],
          ),
        ),
      );
}
