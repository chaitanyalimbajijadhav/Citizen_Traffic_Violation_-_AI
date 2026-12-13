import 'package:flutter/material.dart';

import '../services/api_service.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  List<dynamic> reports = [];
  bool loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final data = await ApiService().getReports();
      if (mounted) {
        setState(() {
          reports = data['items'] as List<dynamic>? ?? [];
          loading = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final submitted = reports.where((r) => r['report_status'] == 'SUBMITTED').length;
    final review = reports.where((r) => r['report_status'] == 'UNDER_REVIEW').length;
    final resolved = reports.where((r) => r['report_status'] == 'VERIFIED').length;

    return Scaffold(
      appBar: AppBar(title: const Text('Citizen Dashboard')),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            FilledButton.icon(
              onPressed: () => Navigator.pushNamed(context, '/report'),
              icon: const Icon(Icons.report),
              label: const Text('Report Violation'),
            ),
            const SizedBox(height: 16),
            Row(children: [
              Expanded(child: _Metric('Submitted', submitted)),
              const SizedBox(width: 8),
              Expanded(child: _Metric('Under Review', review)),
              const SizedBox(width: 8),
              Expanded(child: _Metric('Verified', resolved)),
            ]),
            const SizedBox(height: 20),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                const Text('Recent Reports', style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
                TextButton(onPressed: () => Navigator.pushNamed(context, '/history'), child: const Text('View all')),
              ],
            ),
            if (loading)
              const Padding(padding: EdgeInsets.all(20), child: Center(child: CircularProgressIndicator()))
            else if (reports.isEmpty)
              const Text('No reports submitted yet.')
            else
              ...reports.take(5).map((item) {
                final report = item as Map<String, dynamic>;
                return Card(
                  child: ListTile(
                    title: Text(report['vehicle_number']?.toString() ?? 'Report'),
                    subtitle: Text(report['violation_type']?.toString() ?? ''),
                    trailing: Text(report['report_status']?.toString() ?? ''),
                    onTap: () => Navigator.pushNamed(context, '/report-details', arguments: report['id']),
                  ),
                );
              }),
          ],
        ),
      ),
    );
  }
}

class _Metric extends StatelessWidget {
  final String label;
  final int value;
  const _Metric(this.label, this.value);

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(12)),
        child: Column(children: [
          Text('$value', style: const TextStyle(fontSize: 20, fontWeight: FontWeight.bold)),
          Text(label, textAlign: TextAlign.center),
        ]),
      );
}
