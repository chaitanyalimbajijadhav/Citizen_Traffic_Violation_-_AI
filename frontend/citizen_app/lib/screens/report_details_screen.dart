import 'package:flutter/material.dart';

import '../models/report_model.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/app_widgets.dart';

class ReportDetailsScreen extends StatefulWidget {
  final int reportId;

  const ReportDetailsScreen({super.key, required this.reportId});

  @override
  State<ReportDetailsScreen> createState() => _ReportDetailsScreenState();
}

class _ReportDetailsScreenState extends State<ReportDetailsScreen> {
  final _api = ApiService();
  ReportModel? _report;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    if (mounted && _error != null) {
      setState(() => _error = null);
    }
    try {
      final data = await _api.getReport(widget.reportId);
      if (!mounted) return;
      setState(() => _report = ReportModel.fromMap(data));
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _error = error.message);
    } catch (error) {
      if (!mounted) return;
      setState(
        () => _error =
            'Unable to load report details. Check your connection and try again.',
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final report = _report;
    return Scaffold(
      appBar: AppBar(
        title: Text('Report #${widget.reportId}'),
        actions: [
          IconButton(
            tooltip: 'Refresh details',
            onPressed: _load,
            icon: const Icon(Icons.refresh_rounded),
          ),
        ],
      ),
      body: AppPageFrame(
        child: _error != null
            ? Center(child: ErrorState(message: _error!, onRetry: _load))
            : report == null
                ? const Center(
                    child: SizedBox(
                      width: 28,
                      height: 28,
                      child: CircularProgressIndicator(),
                    ),
                  )
                : ListView(
                    children: [
                      Container(
                        padding: const EdgeInsets.all(24),
                        decoration: BoxDecoration(
                          gradient: const LinearGradient(
                            colors: [
                              AppColors.navy,
                              Color(0xFF21415A),
                              AppColors.sky,
                            ],
                            begin: Alignment.centerLeft,
                            end: Alignment.bottomRight,
                          ),
                          borderRadius: BorderRadius.circular(24),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'REPORT REFERENCE',
                              style: TextStyle(
                                color: Color(0xFFBDEBFF),
                                letterSpacing: 1.4,
                                fontWeight: FontWeight.w700,
                                fontSize: 11,
                              ),
                            ),
                            const SizedBox(height: 7),
                            Text(
                              '#${report.reportId}',
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 30,
                                fontWeight: FontWeight.w800,
                              ),
                            ),
                            const SizedBox(height: 14),
                            StatusBadge(status: report.status),
                          ],
                        ),
                      ),
                      const SizedBox(height: 23),
                      const SectionHeader(
                        title: 'Incident information',
                        subtitle: 'Details returned by the reporting service.',
                      ),
                      const SizedBox(height: 12),
                      AppPanel(
                        child: Column(
                          children: [
                            _DetailRow(
                              icon: Icons.warning_amber_rounded,
                              label: 'Violation type',
                              value: report.violationType == null
                                  ? 'Not provided'
                                  : report.violationTypeLabel,
                            ),
                            const Divider(height: 26),
                            _DetailRow(
                              icon: Icons.directions_car_outlined,
                              label: 'Vehicle registration',
                              value: report.vehicleNumber ?? 'Not provided',
                            ),
                            const Divider(height: 26),
                            _DetailRow(
                              icon: Icons.calendar_month_outlined,
                              label: 'Submitted',
                              value: report.submittedLabel,
                            ),
                            const Divider(height: 26),
                            _DetailRow(
                              icon: Icons.notes_rounded,
                              label: 'Description',
                              value: report.description ??
                                  'No description provided',
                            ),
                            const Divider(height: 26),
                            _DetailRow(
                              icon: Icons.place_outlined,
                              label: 'Location',
                              value: report.locationAddress ??
                                  'Address not provided',
                            ),
                            const Divider(height: 26),
                            _DetailRow(
                              icon: Icons.my_location_outlined,
                              label: 'Coordinates',
                              value:
                                  '${report.latitude.toStringAsFixed(6)}, ${report.longitude.toStringAsFixed(6)}',
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 22),
                      const SectionHeader(
                        title: 'Status',
                        subtitle: 'Latest state reported by the backend.',
                      ),
                      const SizedBox(height: 12),
                      AppPanel(
                        child: Row(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Column(
                              children: [
                                Container(
                                  width: 14,
                                  height: 14,
                                  decoration: const BoxDecoration(
                                    color: AppColors.orange,
                                    shape: BoxShape.circle,
                                  ),
                                ),
                                Container(
                                  width: 2,
                                  height: 46,
                                  color: AppColors.border,
                                ),
                              ],
                            ),
                            const SizedBox(width: 14),
                            Expanded(
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  StatusBadge(status: report.status),
                                  const SizedBox(height: 8),
                                  Text(
                                    'Current status · ${report.submittedLabel}',
                                  ),
                                  const SizedBox(height: 8),
                                  const Text(
                                    'Status history is not included in the report detail response.',
                                  ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      ),
                      const SizedBox(height: 22),
                      const SectionHeader(
                        title: 'Evidence',
                        subtitle:
                            'Evidence details are not included in this report response.',
                      ),
                      const SizedBox(height: 12),
                      const EmptyState(
                        icon: Icons.attach_file_rounded,
                        title: 'Evidence metadata unavailable',
                        message:
                            'The current detail API does not return the evidence list.',
                      ),
                    ],
                  ),
      ),
    );
  }
}

class _DetailRow extends StatelessWidget {
  final IconData icon;
  final String label;
  final String value;

  const _DetailRow({
    required this.icon,
    required this.label,
    required this.value,
  });

  @override
  Widget build(BuildContext context) => Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Icon(icon, size: 20, color: AppColors.orange),
          const SizedBox(width: 12),
          SizedBox(
            width: 145,
            child: Text(
              label,
              style: Theme.of(context).textTheme.bodyMedium,
            ),
          ),
          const SizedBox(width: 10),
          Expanded(
            child: Text(
              value,
              style: Theme.of(context).textTheme.bodyLarge,
            ),
          ),
        ],
      );
}
