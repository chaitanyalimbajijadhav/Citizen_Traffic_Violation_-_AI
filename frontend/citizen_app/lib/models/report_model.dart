class ReportModel {
  static const _violationLabels = {
    'NO_HELMET': 'No Helmet',
    'TRIPLE_RIDING': 'Triple Riding',
    'WRONG_SIDE': 'Wrong Side',
    'WRONG_SIDE_DRIVING': 'Wrong Side',
    'MOBILE_PHONE': 'Mobile Phone Usage',
    'MOBILE_PHONE_WHILE_DRIVING': 'Mobile Phone Usage',
    'MOBILE_USED': 'Mobile Phone Usage',
  };

  final int reportId;
  final int citizenId;
  final String? vehicleNumber;
  final String? violationType;
  final String? description;
  final double latitude;
  final double longitude;
  final String? locationAddress;
  final String status;
  final DateTime createdAt;
  final DateTime updatedAt;

  const ReportModel({
    required this.reportId,
    required this.citizenId,
    this.vehicleNumber,
    this.violationType,
    this.description,
    required this.latitude,
    required this.longitude,
    this.locationAddress,
    required this.status,
    required this.createdAt,
    required this.updatedAt,
  });

  factory ReportModel.fromMap(Map<String, dynamic> map) {
    return ReportModel(
      reportId: (map['id'] as num?)?.toInt() ?? 0,
      citizenId: (map['citizen_id'] as num?)?.toInt() ?? 0,
      vehicleNumber: map['vehicle_number']?.toString(),
      violationType: map['violation_type']?.toString(),
      description: map['description']?.toString(),
      latitude: (map['latitude'] as num?)?.toDouble() ?? 0,
      longitude: (map['longitude'] as num?)?.toDouble() ?? 0,
      locationAddress: map['location_address']?.toString(),
      status: map['report_status']?.toString() ?? 'SUBMITTED',
      createdAt: map['submitted_at'] != null
          ? DateTime.tryParse(map['submitted_at'].toString()) ?? DateTime.now()
          : DateTime.now(),
      updatedAt: map['updated_at'] != null
          ? DateTime.tryParse(map['updated_at'].toString()) ?? DateTime.now()
          : DateTime.now(),
    );
  }

  String get submittedLabel {
    final local = createdAt.toLocal();
    return '${local.year}-${local.month.toString().padLeft(2, '0')}-${local.day.toString().padLeft(2, '0')} '
        '${local.hour.toString().padLeft(2, '0')}:${local.minute.toString().padLeft(2, '0')}';
  }

  String get violationTypeLabel {
    final value = violationType?.trim();
    if (value == null || value.isEmpty) return 'Traffic report';
    final key = value
        .toUpperCase()
        .replaceAll(RegExp(r'[^A-Z0-9]+'), '_')
        .replaceAll(RegExp(r'^_|_$'), '');
    return _violationLabels[key] ?? value;
  }
}
