import 'package:flutter/material.dart';

import '../models/report_model.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/app_widgets.dart';
import 'report_details_screen.dart';

class ReportHistoryScreen extends StatefulWidget {
  const ReportHistoryScreen({super.key});

  @override
  State<ReportHistoryScreen> createState() => _ReportHistoryScreenState();
}

class _ReportHistoryScreenState extends State<ReportHistoryScreen> {
  final _api = ApiService();
  final _searchController = TextEditingController();
  bool _loading = true;
  String? _error;
  String? _selectedStatus;
  List<ReportModel> _reports = [];

  @override
  void initState() {
    super.initState();
    _searchController.addListener(_refreshView);
    _load();
  }

  @override
  void dispose() {
    _searchController
      ..removeListener(_refreshView)
      ..dispose();
    super.dispose();
  }

  void _refreshView() {
    if (mounted) setState(() {});
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final response = await _api.getReports(pageSize: 100);
      final items = (response['items'] as List<dynamic>)
          .map((item) =>
              ReportModel.fromMap(Map<String, dynamic>.from(item as Map)))
          .toList();
      if (!mounted) return;
      setState(() => _reports = items);
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _error = error.message);
    } catch (error) {
      if (!mounted) return;
      setState(
        () => _error = 'Unable to load reports. Check your connection and try again.',
      );
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  List<String> get _statuses {
    final values = _reports.map((report) => report.status).toSet().toList()
      ..sort();
    return values;
  }

  List<ReportModel> get _filteredReports {
    final query = _searchController.text.trim().toLowerCase();
    return _reports.where((report) {
      final matchesStatus =
          _selectedStatus == null || report.status == _selectedStatus;
      final matchesSearch = query.isEmpty ||
          report.reportId.toString().contains(query) ||
          (report.vehicleNumber?.toLowerCase().contains(query) ?? false) ||
          report.violationTypeLabel.toLowerCase().contains(query);
      return matchesStatus && matchesSearch;
    }).toList();
  }

  void _openDetails(ReportModel report) {
    Navigator.of(context).push(
      MaterialPageRoute<void>(
        builder: (_) => ReportDetailsScreen(reportId: report.reportId),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final reports = _filteredReports;
    return Scaffold(
      appBar: AppBar(
        title: const Text('My Reports'),
        actions: [
          IconButton(
            tooltip: 'Refresh reports',
            onPressed: _loading ? null : _load,
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        child: AppPageFrame(
          child: ListView(
            children: [
              Container(
                padding: const EdgeInsets.all(22),
                decoration: BoxDecoration(
                  gradient: const LinearGradient(
                    colors: [AppColors.navy, Color(0xFF21415A), AppColors.sky],
                    begin: Alignment.centerLeft,
                    end: Alignment.bottomRight,
                  ),
                  borderRadius: BorderRadius.circular(24),
                ),
                child: Row(
                  children: [
                    const Icon(Icons.track_changes_rounded,
                        color: Colors.white, size: 40),
                    const SizedBox(width: 14),
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text(
                            'Your submissions',
                            style: TextStyle(
                              color: Colors.white,
                              fontSize: 21,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            _loading
                                ? 'Loading your reports…'
                                : '${_reports.length} reports retrieved from your account',
                            style: const TextStyle(color: Colors.white70),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 20),
              TextField(
                controller: _searchController,
                decoration: InputDecoration(
                  hintText: 'Search ID, vehicle or violation',
                  prefixIcon: const Icon(Icons.search_rounded),
                  suffixIcon: _searchController.text.isEmpty
                      ? null
                      : IconButton(
                          tooltip: 'Clear search',
                          onPressed: _searchController.clear,
                          icon: const Icon(Icons.close_rounded),
                        ),
                ),
              ),
              if (!_loading && _statuses.length > 1) ...[
                const SizedBox(height: 13),
                SingleChildScrollView(
                  scrollDirection: Axis.horizontal,
                  child: Row(
                    children: [
                      _StatusFilterChip(
                        label: 'All statuses',
                        selected: _selectedStatus == null,
                        onTap: () => setState(() => _selectedStatus = null),
                      ),
                      ..._statuses.map(
                        (status) => _StatusFilterChip(
                          label: status.replaceAll('_', ' '),
                          selected: _selectedStatus == status,
                          onTap: () => setState(() => _selectedStatus = status),
                        ),
                      ),
                    ],
                  ),
                ),
              ],
              const SizedBox(height: 20),
              if (_loading)
                const LoadingCards(count: 5)
              else if (_error != null)
                ErrorState(message: _error!, onRetry: _load)
              else if (_reports.isEmpty)
                EmptyState(
                  icon: Icons.receipt_long_rounded,
                  title: 'No reports yet',
                  message:
                      'When you submit a traffic report, it will appear here.',
                  action: FilledButton.icon(
                    onPressed: () => Navigator.pushNamed(context, '/report'),
                    icon: const Icon(Icons.add_rounded),
                    label: const Text('Report a violation'),
                  ),
                )
              else if (reports.isEmpty)
                const EmptyState(
                  icon: Icons.search_off_rounded,
                  title: 'No matching reports',
                  message: 'Try a different report ID, vehicle, or status.',
                )
              else ...[
                SectionHeader(
                  title: 'Report activity',
                  subtitle: '${reports.length} shown',
                ),
                const SizedBox(height: 12),
                ...reports.map(
                  (report) => _HistoryTile(
                    report: report,
                    onTap: () => _openDetails(report),
                  ),
                ),
              ],
            ],
          ),
        ),
      ),
      bottomNavigationBar: const AppNavigationBar(selectedRoute: '/history'),
    );
  }
}

class _StatusFilterChip extends StatelessWidget {
  final String label;
  final bool selected;
  final VoidCallback onTap;

  const _StatusFilterChip({
    required this.label,
    required this.selected,
    required this.onTap,
  });

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(right: 8),
        child: FilterChip(
          label: Text(label),
          selected: selected,
          onSelected: (_) => onTap(),
          selectedColor: AppColors.orange.withValues(alpha: .13),
          checkmarkColor: AppColors.orange,
          side: BorderSide(
            color: selected ? AppColors.orange : AppColors.border,
          ),
        ),
      );
}

class _HistoryTile extends StatelessWidget {
  final ReportModel report;
  final VoidCallback onTap;

  const _HistoryTile({required this.report, required this.onTap});

  @override
  Widget build(BuildContext context) => Card(
        margin: const EdgeInsets.only(bottom: 11),
        clipBehavior: Clip.antiAlias,
        child: InkWell(
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.all(17),
            child: Row(
              children: [
                Container(
                  height: 48,
                  width: 48,
                  decoration: BoxDecoration(
                    color: AppColors.sky.withValues(alpha: .13),
                    borderRadius: BorderRadius.circular(16),
                  ),
                  child: const Icon(Icons.report_outlined,
                      color: AppColors.orange),
                ),
                const SizedBox(width: 14),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        report.violationTypeLabel,
                        style: Theme.of(context).textTheme.titleMedium,
                      ),
                      const SizedBox(height: 5),
                      Text(
                        '#${report.reportId}'
                        '${report.vehicleNumber == null ? '' : ' · ${report.vehicleNumber}'}',
                      ),
                      const SizedBox(height: 3),
                      Text(report.submittedLabel),
                    ],
                  ),
                ),
                const SizedBox(width: 8),
                Column(
                  crossAxisAlignment: CrossAxisAlignment.end,
                  children: [
                    StatusBadge(status: report.status),
                    const SizedBox(height: 8),
                    const Icon(Icons.arrow_forward_rounded, size: 18),
                  ],
                ),
              ],
            ),
          ),
        ),
      );
}
