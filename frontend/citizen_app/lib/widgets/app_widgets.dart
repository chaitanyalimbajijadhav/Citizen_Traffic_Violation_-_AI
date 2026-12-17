import 'package:flutter/material.dart';

import '../theme/app_theme.dart';

class AppPageFrame extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;

  const AppPageFrame({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.fromLTRB(20, 12, 20, 28),
  });

  @override
  Widget build(BuildContext context) {
    return Align(
      alignment: Alignment.topCenter,
      child: ConstrainedBox(
        constraints: const BoxConstraints(maxWidth: 1180),
        child: Padding(padding: padding, child: child),
      ),
    );
  }
}

class SectionHeader extends StatelessWidget {
  final String title;
  final String? subtitle;
  final Widget? action;

  const SectionHeader({
    super.key,
    required this.title,
    this.subtitle,
    this.action,
  });

  @override
  Widget build(BuildContext context) => Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: Theme.of(context).textTheme.titleLarge),
                if (subtitle != null) ...[
                  const SizedBox(height: 4),
                  Text(subtitle!,
                      style: Theme.of(context).textTheme.bodyMedium),
                ],
              ],
            ),
          ),
          if (action != null) action!,
        ],
      );
}

class AppPanel extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final Color? color;

  const AppPanel({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(20),
    this.color,
  });

  @override
  Widget build(BuildContext context) => Card(
        color: color,
        child: Padding(padding: padding, child: child),
      );
}

class BrandMark extends StatelessWidget {
  final double size;
  const BrandMark({super.key, this.size = 46});

  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          gradient: const LinearGradient(
            colors: [AppColors.orange, AppColors.sky],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
          borderRadius: BorderRadius.circular(size * .32),
          boxShadow: [
            BoxShadow(
              color: AppColors.orange.withValues(alpha: .18),
              blurRadius: 18,
              offset: const Offset(0, 7),
            ),
          ],
        ),
        child:
            Icon(Icons.shield_rounded, size: size * .53, color: Colors.white),
      );
}

class StatusBadge extends StatelessWidget {
  final String status;
  const StatusBadge({super.key, required this.status});

  @override
  Widget build(BuildContext context) {
    final normalized = status.toUpperCase().replaceAll('_', ' ');
    final Color color;
    if (normalized.contains('REJECT')) {
      color = AppColors.error;
    } else if (normalized.contains('APPROV') ||
        normalized.contains('RESOLV') ||
        normalized.contains('CLOSED')) {
      color = AppColors.success;
    } else if (normalized.contains('REVIEW') ||
        normalized.contains('PENDING')) {
      color = AppColors.warning;
    } else {
      color = AppColors.orange;
    }
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 11, vertical: 7),
      decoration: BoxDecoration(
        color: color.withValues(alpha: .10),
        borderRadius: BorderRadius.circular(99),
      ),
      child: Text(
        status.replaceAll('_', ' '),
        style: TextStyle(
          color: color,
          fontSize: 12,
          fontWeight: FontWeight.w700,
        ),
      ),
    );
  }
}

class EmptyState extends StatelessWidget {
  final IconData icon;
  final String title;
  final String message;
  final Widget? action;

  const EmptyState({
    super.key,
    required this.icon,
    required this.title,
    required this.message,
    this.action,
  });

  @override
  Widget build(BuildContext context) => AppPanel(
        padding: const EdgeInsets.symmetric(horizontal: 28, vertical: 38),
        child: Column(
          children: [
            Container(
              width: 68,
              height: 68,
              decoration: BoxDecoration(
                color: AppColors.sky.withValues(alpha: .14),
                borderRadius: BorderRadius.circular(22),
              ),
              child: Icon(icon, size: 32, color: AppColors.orange),
            ),
            const SizedBox(height: 16),
            Text(title, style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 6),
            Text(message, textAlign: TextAlign.center),
            if (action != null) ...[const SizedBox(height: 18), action!],
          ],
        ),
      );
}

class ErrorState extends StatelessWidget {
  final String message;
  final VoidCallback? onRetry;

  const ErrorState({super.key, required this.message, this.onRetry});

  @override
  Widget build(BuildContext context) => AppPanel(
        child: Row(
          children: [
            const Icon(Icons.error_outline, color: AppColors.error),
            const SizedBox(width: 12),
            Expanded(child: Text(message)),
            if (onRetry != null)
              TextButton(onPressed: onRetry, child: const Text('Retry')),
          ],
        ),
      );
}

class LoadingCards extends StatelessWidget {
  final int count;
  const LoadingCards({super.key, this.count = 3});

  @override
  Widget build(BuildContext context) => Column(
        children: List.generate(
          count,
          (index) => Container(
            height: 76,
            margin: const EdgeInsets.only(bottom: 12),
            decoration: BoxDecoration(
              color: AppColors.border.withValues(alpha: .72),
              borderRadius: BorderRadius.circular(18),
            ),
          ),
        ),
      );
}

class AppNavigationBar extends StatelessWidget {
  final String selectedRoute;
  const AppNavigationBar({super.key, required this.selectedRoute});

  static const _routes = ['/home', '/report', '/history', '/profile'];
  static const _items = [
    NavigationDestination(
      icon: Icon(Icons.home_outlined),
      selectedIcon: Icon(Icons.home_rounded),
      label: 'Home',
    ),
    NavigationDestination(
      icon: Icon(Icons.add_a_photo_outlined),
      selectedIcon: Icon(Icons.add_a_photo_rounded),
      label: 'Report',
    ),
    NavigationDestination(
      icon: Icon(Icons.receipt_long_outlined),
      selectedIcon: Icon(Icons.receipt_long_rounded),
      label: 'My Reports',
    ),
    NavigationDestination(
      icon: Icon(Icons.person_outline_rounded),
      selectedIcon: Icon(Icons.person_rounded),
      label: 'Profile',
    ),
  ];

  @override
  Widget build(BuildContext context) {
    final currentIndex =
        _routes.indexOf(selectedRoute).clamp(0, _routes.length - 1);
    return NavigationBar(
      selectedIndex: currentIndex,
      backgroundColor: Theme.of(context).colorScheme.surface,
      indicatorColor: AppColors.orange.withValues(alpha: .13),
      height: 72,
      destinations: _items,
      onDestinationSelected: (index) {
        if (_routes[index] == selectedRoute) return;
        Navigator.pushNamedAndRemoveUntil(
          context,
          _routes[index],
          (route) => route.isFirst,
        );
      },
    );
  }
}
