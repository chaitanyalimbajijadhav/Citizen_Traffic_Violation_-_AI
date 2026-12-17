import 'package:flutter/material.dart';

import '../widgets/app_widgets.dart';

class NotificationsScreen extends StatelessWidget {
  const NotificationsScreen({super.key});

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Notifications')),
        body: AppPageFrame(
          child: Center(
            child: EmptyState(
              icon: Icons.notifications_none_rounded,
              title: 'No notifications yet',
              message:
                  'Live notifications are not configured. Check My Reports to see the latest status from the backend.',
              action: FilledButton.icon(
                onPressed: () => Navigator.pushNamedAndRemoveUntil(
                  context,
                  '/history',
                  (route) => route.isFirst,
                ),
                icon: const Icon(Icons.receipt_long),
                label: const Text('Open My Reports'),
              ),
            ),
          ),
        ),
      );
}
