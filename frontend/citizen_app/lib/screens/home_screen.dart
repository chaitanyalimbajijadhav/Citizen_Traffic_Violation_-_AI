import 'package:flutter/material.dart';

import '../models/report_model.dart';
import '../models/user_model.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/app_widgets.dart';
import 'report_details_screen.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final _api = ApiService();
  bool _loading = true;
  String? _error;
  UserModel? _user;
  List<ReportModel> _reports = [];

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final values = await Future.wait([
        _api.getMe(),
        _api.getReports(pageSize: 100),
      ]);
      final me = values[0];
      final response = values[1];
      final items = (response['items'] as List<dynamic>)
          .map((item) =>
              ReportModel.fromMap(Map<String, dynamic>.from(item as Map)))
          .toList();
      if (!mounted) return;
      setState(() {
        _user = UserModel.fromMap(me);
        _reports = items;
      });
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  int _countStatus(List<String> statuses) => _reports
      .where((report) => statuses.contains(report.status.toUpperCase()))
      .length;

  void _openDetails(ReportModel report) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => ReportDetailsScreen(reportId: report.reportId),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final name = _user?.name.trim();
    return Scaffold(
      appBar: AppBar(
        title: const Row(
          children: [
            BrandMark(size: 34),
            SizedBox(width: 10),
            Text('CivicRoad'),
          ],
        ),
        actions: [
          PopupMenuButton<String>(
            tooltip: 'More',
            onSelected: (route) => Navigator.pushNamed(context, route),
            itemBuilder: (context) => const [
              PopupMenuItem(
                  value: '/notifications', child: Text('Notifications')),
              PopupMenuItem(
                  value: '/safety', child: Text('Traffic Safety Guide')),
              PopupMenuItem(value: '/help', child: Text('Help & Support')),
              PopupMenuItem(value: '/about', child: Text('About')),
            ],
          ),
          const SizedBox(width: 6),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        child: AppPageFrame(
          child: ListView(
            children: [
              _GreetingHero(
                name: name == null || name.isEmpty ? 'Citizen' : name,
                onReport: () => Navigator.pushNamed(context, '/report'),
                onProfile: () => Navigator.pushNamed(context, '/profile'),
              ),
              const SizedBox(height: 28),
              const SectionHeader(
                title: 'Your activity',
                subtitle: 'A clear view of your contributions to safer roads.',
              ),
              const SizedBox(height: 14),
              if (_loading)
                const LoadingCards(count: 2)
              else if (_error != null)
                ErrorState(message: _error!, onRetry: _load)
              else
                _StatsGrid(
                  total: _reports.length,
                  pending: _countStatus(const [
                    'SUBMITTED',
                    'UNDER_REVIEW',
                    'PENDING',
                  ]),
                  approved:
                      _countStatus(const ['APPROVED', 'RESOLVED', 'CLOSED']),
                  rejected: _countStatus(const ['REJECTED']),
                ),
              const SizedBox(height: 28),
              const SectionHeader(
                title: 'Quick actions',
                subtitle: 'Everything you need, one tap away.',
              ),
              const SizedBox(height: 14),
              const _QuickActions(),
              const SizedBox(height: 28),
              SectionHeader(
                title: 'Recent reports',
                subtitle: 'Your latest submissions and their current status.',
                action: TextButton(
                  onPressed: () => Navigator.pushNamed(context, '/history'),
                  child: const Text('View all'),
                ),
              ),
              const SizedBox(height: 12),
              if (_loading)
                const LoadingCards(count: 2)
              else if (_error != null)
                ErrorState(message: _error!, onRetry: _load)
              else if (_reports.isEmpty)
                EmptyState(
                  icon: Icons.receipt_long_rounded,
                  title: 'Your report history starts here',
                  message:
                      'Submit a report when you notice a traffic safety concern.',
                  action: FilledButton.icon(
                    onPressed: () => Navigator.pushNamed(context, '/report'),
                    icon: const Icon(Icons.add_rounded),
                    label: const Text('Create a report'),
                  ),
                )
              else
                ..._reports.take(4).map(
                      (report) => _ReportTile(
                        report: report,
                        onTap: () => _openDetails(report),
                      ),
                    ),
              const SizedBox(height: 16),
              AppPanel(
                padding: const EdgeInsets.all(18),
                child: Row(
                  children: [
                    const Icon(Icons.lightbulb_outline_rounded,
                        color: AppColors.orange),
                    const SizedBox(width: 12),
                    const Expanded(
                      child: Text(
                        'A safer commute starts with a little awareness.',
                      ),
                    ),
                    TextButton(
                      onPressed: () => Navigator.pushNamed(context, '/safety'),
                      child: Text(
                        'Safety tips',
                        style: TextStyle(color: theme.colorScheme.primary),
                      ),
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
      bottomNavigationBar: const AppNavigationBar(selectedRoute: '/home'),
    );
  }
}

class _GreetingHero extends StatelessWidget {
  final String name;
  final VoidCallback onReport;
  final VoidCallback onProfile;

  const _GreetingHero({
    required this.name,
    required this.onReport,
    required this.onProfile,
  });

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(28),
        decoration: BoxDecoration(
          gradient: const LinearGradient(
            colors: [AppColors.navy, Color(0xFF21415A), AppColors.sky],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
          borderRadius: BorderRadius.circular(28),
        ),
        child: LayoutBuilder(
          builder: (context, constraints) {
            final compact = constraints.maxWidth < 590;
            final greeting = Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'CITIZEN DASHBOARD',
                  style: TextStyle(
                    color: Color(0xFFBDEBFF),
                    fontSize: 11,
                    fontWeight: FontWeight.w800,
                    letterSpacing: 1.5,
                  ),
                ),
                const SizedBox(height: 12),
                Text(
                  'Good day, $name',
                  style: TextStyle(
                    color: Colors.white,
                    fontSize: compact ? 27 : 34,
                    fontWeight: FontWeight.w800,
                  ),
                ),
                const SizedBox(height: 8),
                const Text(
                  'Your voice helps make every road safer.',
                  style: TextStyle(color: Colors.white70),
                ),
                const SizedBox(height: 22),
                Wrap(
                  spacing: 10,
                  runSpacing: 10,
                  children: [
                    FilledButton.icon(
                      onPressed: onReport,
                      style: FilledButton.styleFrom(
                        backgroundColor: Colors.white,
                        foregroundColor: AppColors.navy,
                      ),
                      icon: const Icon(Icons.add_rounded),
                      label: const Text('Report a violation'),
                    ),
                    OutlinedButton.icon(
                      onPressed: onProfile,
                      style: OutlinedButton.styleFrom(
                        foregroundColor: Colors.white,
                        side: BorderSide(
                            color: Colors.white.withValues(alpha: .5)),
                      ),
                      icon: const Icon(Icons.person_outline),
                      label: const Text('My profile'),
                    ),
                  ],
                ),
              ],
            );
            if (compact) return greeting;
            return Row(
              children: [
                Expanded(child: greeting),
                const SizedBox(width: 20),
                Container(
                  height: 150,
                  width: 150,
                  decoration: BoxDecoration(
                    color: Colors.white.withValues(alpha: .12),
                    borderRadius: BorderRadius.circular(40),
                  ),
                  child: const Icon(
                    Icons.shield_moon_rounded,
                    size: 78,
                    color: Colors.white,
                  ),
                ),
              ],
            );
          },
        ),
      );
}

class _StatsGrid extends StatelessWidget {
  final int total;
  final int pending;
  final int approved;
  final int rejected;

  const _StatsGrid({
    required this.total,
    required this.pending,
    required this.approved,
    required this.rejected,
  });

  @override
  Widget build(BuildContext context) => LayoutBuilder(
        builder: (context, constraints) {
          final columns = constraints.maxWidth > 850
              ? 4
              : constraints.maxWidth > 540
                  ? 2
                  : 2;
          final width = (constraints.maxWidth - (columns - 1) * 12) / columns;
          final values = [
            ('Total reports', total, Icons.assignment_outlined, AppColors.sky),
            (
              'In progress',
              pending,
              Icons.timelapse_rounded,
              AppColors.warning
            ),
            ('Resolved', approved, Icons.task_alt_rounded, AppColors.success),
            ('Rejected', rejected, Icons.block_outlined, AppColors.error),
          ];
          return Wrap(
            spacing: 12,
            runSpacing: 12,
            children: values
                .map(
                  (value) => SizedBox(
                    width: width,
                    child: AppPanel(
                      padding: const EdgeInsets.all(18),
                      child: Row(
                        children: [
                          Container(
                            width: 46,
                            height: 46,
                            decoration: BoxDecoration(
                              color: value.$4.withValues(alpha: .12),
                              borderRadius: BorderRadius.circular(15),
                            ),
                            child: Icon(value.$3, color: value.$4),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  '${value.$2}',
                                  style: Theme.of(context)
                                      .textTheme
                                      .titleLarge
                                      ?.copyWith(fontSize: 23),
                                ),
                                Text(value.$1,
                                    style:
                                        Theme.of(context).textTheme.bodyMedium),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                )
                .toList(),
          );
        },
      );
}

class _QuickActions extends StatelessWidget {
  const _QuickActions();

  static const _actions = [
    ('Report Violation', Icons.add_a_photo_outlined, '/report'),
    ('My Reports', Icons.receipt_long_outlined, '/history'),
    ('Track Report', Icons.location_searching_rounded, '/history'),
    ('Profile', Icons.person_outline_rounded, '/profile'),
    ('Safety Guide', Icons.health_and_safety_outlined, '/safety'),
    ('Help & Support', Icons.support_agent_outlined, '/help'),
  ];

  @override
  Widget build(BuildContext context) => LayoutBuilder(
        builder: (context, constraints) {
          final columns = constraints.maxWidth > 780
              ? 3
              : constraints.maxWidth > 500
                  ? 3
                  : 2;
          final width = (constraints.maxWidth - (columns - 1) * 12) / columns;
          return Wrap(
            spacing: 12,
            runSpacing: 12,
            children: _actions
                .map(
                  (item) => SizedBox(
                    width: width,
                    child: _ActionCard(
                      title: item.$1,
                      icon: item.$2,
                      onTap: () => Navigator.pushNamed(context, item.$3),
                    ),
                  ),
                )
                .toList(),
          );
        },
      );
}

class _ActionCard extends StatelessWidget {
  final String title;
  final IconData icon;
  final VoidCallback onTap;

  const _ActionCard({
    required this.title,
    required this.icon,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) => Card(
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(17),
            child: Row(
              children: [
                Icon(icon, color: AppColors.orange),
                const SizedBox(width: 10),
                Expanded(
                  child: Text(title,
                      style: Theme.of(context).textTheme.titleMedium),
                ),
                const Icon(Icons.arrow_forward_ios_rounded, size: 14),
              ],
            ),
          ),
        ),
      );
}

class _ReportTile extends StatelessWidget {
  final ReportModel report;
  final VoidCallback onTap;

  const _ReportTile({required this.report, required this.onTap});

  @override
  Widget build(BuildContext context) => Card(
        margin: const EdgeInsets.only(bottom: 10),
        clipBehavior: Clip.antiAlias,
        child: ListTile(
          onTap: onTap,
          contentPadding:
              const EdgeInsets.symmetric(horizontal: 18, vertical: 8),
          leading: Container(
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              color: AppColors.sky.withValues(alpha: .13),
              borderRadius: BorderRadius.circular(14),
            ),
            child: const Icon(Icons.report_gmailerrorred_outlined,
                color: AppColors.orange),
          ),
          title: Text(
            report.violationTypeLabel,
            style: Theme.of(context).textTheme.titleMedium,
          ),
          subtitle: Text('#${report.reportId} · ${report.submittedLabel}'),
          trailing: StatusBadge(status: report.status),
        ),
      );
}
