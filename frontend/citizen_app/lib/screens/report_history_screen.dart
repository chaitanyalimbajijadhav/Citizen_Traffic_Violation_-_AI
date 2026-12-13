import 'package:flutter/material.dart';

import '../services/api_service.dart';

class ReportHistoryScreen extends StatefulWidget {
  const ReportHistoryScreen({super.key});

  @override
  State<ReportHistoryScreen> createState() => _ReportHistoryScreenState();
}

class _ReportHistoryScreenState extends State<ReportHistoryScreen> {
  List<dynamic> _reports = [];
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final data = await ApiService().getReports();
      setState(() {
        _reports = data['items'] as List<dynamic>? ?? [];
        _loading = false;
      });
    } catch (error) {
      setState(() {
        _error = error is FormatException ? error.message : 'Unable to load reports';
        _loading = false;
      });
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('My Reports')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(child: Text(_error!))
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView.builder(
                    padding: const EdgeInsets.all(16),
                    itemCount: _reports.length,
                    itemBuilder: (_, index) {
                      final report = _reports[index] as Map<String, dynamic>;
                      return Card(
                        child: ListTile(
                          title: Text(report['vehicle_number']?.toString() ?? 'Vehicle'),
                          subtitle: Text('${report['violation_type']} · ${report['location_address'] ?? ''}'),
                          trailing: Text(report['report_status']?.toString() ?? ''),
                          onTap: () => Navigator.pushNamed(
                            context,
                            '/report-details',
                            arguments: report['id'],
                          ),
                        ),
                      );
                    },
                  ),
                ),
    );
  }
}
