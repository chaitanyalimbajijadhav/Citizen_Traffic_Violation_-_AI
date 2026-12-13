import 'package:flutter/material.dart';

import '../services/api_service.dart';

class ReportDetailsScreen extends StatefulWidget {
  const ReportDetailsScreen({super.key});

  @override
  State<ReportDetailsScreen> createState() => _ReportDetailsScreenState();
}

class _ReportDetailsScreenState extends State<ReportDetailsScreen> {
  Map<String, dynamic>? _report;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final id = ModalRoute.of(context)?.settings.arguments;
    if (id is int && _report == null) _load(id);
  }

  Future<void> _load(int id) async {
    try {
      final report = await ApiService().getReport(id);
      if (mounted) setState(() => _report = report);
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    final report = _report;
    return Scaffold(
      appBar: AppBar(title: const Text('Report Details')),
      body: report == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(20),
              children: [
                Text('Report #${report['id']}', style: Theme.of(context).textTheme.headlineSmall),
                const SizedBox(height: 16),
                Text('Vehicle: ${report['vehicle_number'] ?? '-'}'),
                Text('Violation: ${report['violation_type'] ?? '-'}'),
                Text('Status: ${report['report_status'] ?? '-'}'),
                Text('Location: ${report['location_address'] ?? '-'}'),
                const SizedBox(height: 12),
                Text(report['description']?.toString() ?? ''),
              ],
            ),
    );
  }
}
