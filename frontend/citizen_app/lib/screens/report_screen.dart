import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:geolocator/geolocator.dart';
import 'package:image_picker/image_picker.dart';

import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/app_widgets.dart';

const supportedViolationTypes = <String, String>{
  'NO_HELMET': 'No Helmet',
  'TRIPLE_RIDING': 'Triple Riding',
  'WRONG_SIDE': 'Wrong Side',
  'MOBILE_PHONE': 'Mobile Phone Usage',
};

class ReportScreen extends StatefulWidget {
  const ReportScreen({super.key});

  @override
  State<ReportScreen> createState() => _ReportScreenState();
}

class _ReportScreenState extends State<ReportScreen> {
  final _formKey = GlobalKey<FormState>();
  final _vehicleController = TextEditingController();
  final _descriptionController = TextEditingController();
  final _locationController = TextEditingController();
  final _picker = ImagePicker();
  final _api = ApiService();

  String _violationType = 'NO_HELMET';
  Position? _position;
  XFile? _evidence;
  Uint8List? _evidencePreview;
  int? _createdReportId;
  bool _gettingLocation = false;
  bool _isSubmitting = false;
  String? _errorMessage;

  @override
  void dispose() {
    _vehicleController.dispose();
    _descriptionController.dispose();
    _locationController.dispose();
    super.dispose();
  }

  Future<void> _getLocation() async {
    setState(() {
      _gettingLocation = true;
      _errorMessage = null;
    });
    try {
      final serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) {
        throw const ApiException(
          'Location services are disabled. Enable GPS and try again.',
        );
      }
      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }
      if (permission == LocationPermission.denied) {
        throw const ApiException('Location permission was denied.');
      }
      if (permission == LocationPermission.deniedForever) {
        throw const ApiException(
          'Location permission is permanently denied. Enable it in app settings.',
        );
      }
      final position = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.high,
        ),
      );
      if (!mounted) return;
      setState(() => _position = position);
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _errorMessage = error.message);
    } catch (_) {
      if (!mounted) return;
      setState(() => _errorMessage = 'Unable to fetch your GPS location.');
    } finally {
      if (mounted) setState(() => _gettingLocation = false);
    }
  }

  Future<void> _pickEvidence(ImageSource source, {bool video = false}) async {
    try {
      final file = video
          ? await _picker.pickVideo(
              source: source, maxDuration: const Duration(minutes: 2))
          : await _picker.pickImage(
              source: source, maxWidth: 1920, imageQuality: 88);
      if (file == null) return;
      final bytes = await file.readAsBytes();
      final lowerName = file.name.toLowerCase();
      final supported = lowerName.endsWith('.jpg') ||
          lowerName.endsWith('.jpeg') ||
          lowerName.endsWith('.png') ||
          lowerName.endsWith('.mp4') ||
          lowerName.endsWith('.mov');
      if (!supported) {
        throw const ApiException(
            'Supported evidence types are JPG, PNG, MP4 and MOV.');
      }
      if (bytes.length > 50 * 1024 * 1024) {
        throw const ApiException('Evidence must be 50 MB or smaller.');
      }
      if (!mounted) return;
      setState(() {
        _evidence = file;
        _evidencePreview = lowerName.endsWith('.png') ||
                lowerName.endsWith('.jpg') ||
                lowerName.endsWith('.jpeg')
            ? bytes
            : null;
        _errorMessage = null;
      });
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _errorMessage = error.message);
    } catch (_) {
      if (!mounted) return;
      setState(() => _errorMessage = 'Unable to select evidence.');
    }
  }

  void _removeEvidence() {
    setState(() {
      _evidence = null;
      _evidencePreview = null;
    });
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    if (_position == null) {
      setState(
          () => _errorMessage = 'Fetch your GPS location before submitting.');
      return;
    }
    if (_isSubmitting) return;

    setState(() {
      _isSubmitting = true;
      _errorMessage = null;
    });

    try {
      Map<String, dynamic> report;
      if (_createdReportId == null) {
        report = await _api.createReport(
          violationType: _violationType,
          vehicleNumber: _vehicleController.text,
          description: _descriptionController.text,
          latitude: _position!.latitude,
          longitude: _position!.longitude,
          locationAddress: _locationController.text,
        );
        _createdReportId = (report['id'] as num).toInt();
      } else {
        report = await _api.getReport(_createdReportId!);
      }

      if (_evidence != null) {
        await _api.uploadEvidence(
          reportId: _createdReportId!,
          filename: _evidence!.name,
          bytes: await _evidence!.readAsBytes(),
        );
      }

      if (!mounted) return;
      final status = report['report_status']?.toString() ?? 'SUBMITTED';
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
            content: Text('Report #$_createdReportId submitted - $status')),
      );
      Navigator.pushReplacementNamed(context, '/home');
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _errorMessage = error.message);
    } catch (_) {
      if (!mounted) return;
      setState(() => _errorMessage =
          'Unable to submit the report. Retry evidence upload without recreating the report.');
    } finally {
      if (mounted) setState(() => _isSubmitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Report Violation'),
        actions: [
          IconButton(
            tooltip: 'Help',
            onPressed: () => Navigator.pushNamed(context, '/help'),
            icon: const Icon(Icons.help_outline_rounded),
          ),
        ],
      ),
      body: SafeArea(
        child: AppPageFrame(
          child: Form(
            key: _formKey,
            child: ListView(
              children: [
                Container(
                  padding: const EdgeInsets.all(22),
                  decoration: BoxDecoration(
                    gradient: const LinearGradient(
                      colors: [
                        AppColors.navy,
                        Color(0xFF21415A),
                        AppColors.sky
                      ],
                      begin: Alignment.centerLeft,
                      end: Alignment.bottomRight,
                    ),
                    borderRadius: BorderRadius.circular(24),
                  ),
                  child: const Row(
                    children: [
                      Icon(Icons.fact_check_outlined,
                          size: 42, color: Colors.white),
                      SizedBox(width: 16),
                      Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Help improve road safety',
                              style: TextStyle(
                                color: Colors.white,
                                fontWeight: FontWeight.w800,
                                fontSize: 21,
                              ),
                            ),
                            SizedBox(height: 5),
                            Text(
                              'Share clear details so the incident can be reviewed.',
                              style: TextStyle(color: Colors.white70),
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 22),
                const SectionHeader(
                  title: 'Incident details',
                  subtitle: 'Fields are sent to the citizen reporting service.',
                ),
                const SizedBox(height: 12),
                LayoutBuilder(
                  builder: (context, constraints) {
                    final sideBySide = constraints.maxWidth > 680;
                    final categoryField = DropdownButtonFormField<String>(
                      key: ValueKey(_violationType),
                      initialValue: _violationType,
                      decoration: const InputDecoration(
                        labelText: 'Violation category',
                        prefixIcon: Icon(Icons.category_outlined),
                      ),
                      items: supportedViolationTypes.entries
                          .map((entry) => DropdownMenuItem(
                              value: entry.key, child: Text(entry.value)))
                          .toList(),
                      onChanged: (value) => setState(
                          () => _violationType = value ?? _violationType),
                    );
                    final vehicleField = TextFormField(
                      controller: _vehicleController,
                      textCapitalization: TextCapitalization.characters,
                      decoration: const InputDecoration(
                        labelText: 'Vehicle registration (optional)',
                        hintText: 'MH12AB1234',
                        prefixIcon: Icon(Icons.directions_car_outlined),
                      ),
                      validator: (value) {
                        final vehicle =
                            value?.replaceAll(RegExp(r'\s+'), '') ?? '';
                        if (vehicle.isEmpty) return null;
                        if (!RegExp(r'^[A-Za-z0-9-]{3,30}$')
                            .hasMatch(vehicle)) {
                          return 'Enter a valid registration number';
                        }
                        return null;
                      },
                    );
                    if (!sideBySide) {
                      return Column(
                        children: [
                          categoryField,
                          const SizedBox(height: 13),
                          vehicleField,
                        ],
                      );
                    }
                    return Row(
                      children: [
                        Expanded(child: categoryField),
                        const SizedBox(width: 14),
                        Expanded(child: vehicleField),
                      ],
                    );
                  },
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _descriptionController,
                  maxLines: 4,
                  maxLength: 2000,
                  decoration: const InputDecoration(
                    labelText: 'What happened?',
                    hintText:
                        'Describe the incident, direction of travel, and other relevant details.',
                    alignLabelWithHint: true,
                    prefixIcon: Padding(
                      padding: EdgeInsets.only(bottom: 62),
                      child: Icon(Icons.notes_rounded),
                    ),
                  ),
                  validator: (value) {
                    if (_vehicleController.text.trim().isEmpty &&
                        (value == null || value.trim().isEmpty)) {
                      return 'Add a description or vehicle registration';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 22),
                const SectionHeader(
                  title: 'Incident location',
                  subtitle:
                      'Precise coordinates help identify where it happened.',
                ),
                const SizedBox(height: 12),
                AppPanel(
                  padding: const EdgeInsets.all(18),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      Row(
                        children: [
                          Container(
                            width: 46,
                            height: 46,
                            decoration: BoxDecoration(
                              color: AppColors.sky.withValues(alpha: .14),
                              borderRadius: BorderRadius.circular(15),
                            ),
                            child: const Icon(Icons.my_location_rounded,
                                color: AppColors.orange),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: Text(
                              _position == null
                                  ? 'Location not captured'
                                  : 'Location captured',
                              style: Theme.of(context).textTheme.titleMedium,
                            ),
                          ),
                          IconButton(
                            tooltip: 'Refresh location',
                            onPressed: _gettingLocation ? null : _getLocation,
                            icon: const Icon(Icons.refresh_rounded),
                          ),
                        ],
                      ),
                      const SizedBox(height: 12),
                      if (_position == null)
                        OutlinedButton.icon(
                          onPressed: _gettingLocation ? null : _getLocation,
                          icon: _gettingLocation
                              ? const SizedBox(
                                  width: 18,
                                  height: 18,
                                  child:
                                      CircularProgressIndicator(strokeWidth: 2),
                                )
                              : const Icon(Icons.location_searching_rounded),
                          label: Text(_gettingLocation
                              ? 'Finding location…'
                              : 'Use current GPS location'),
                        )
                      else
                        Container(
                          padding: const EdgeInsets.all(13),
                          decoration: BoxDecoration(
                            color: AppColors.success.withValues(alpha: .07),
                            borderRadius: BorderRadius.circular(13),
                          ),
                          child: Text(
                            'LAT  ${_position!.latitude.toStringAsFixed(6)}    '
                            'LNG  ${_position!.longitude.toStringAsFixed(6)}',
                            style: const TextStyle(
                              color: AppColors.success,
                              fontWeight: FontWeight.w700,
                              fontFeatures: [FontFeature.tabularFigures()],
                            ),
                            textAlign: TextAlign.center,
                          ),
                        ),
                      const SizedBox(height: 14),
                      TextFormField(
                        controller: _locationController,
                        decoration: const InputDecoration(
                          labelText: 'Landmark or address (optional)',
                          prefixIcon: Icon(Icons.place_outlined),
                        ),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 22),
                const SectionHeader(
                  title: 'Add evidence',
                  subtitle: 'JPG, PNG, MP4 or MOV up to 50 MB.',
                ),
                const SizedBox(height: 12),
                AppPanel(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      if (_evidence == null)
                        LayoutBuilder(
                          builder: (context, constraints) {
                            final vertical = constraints.maxWidth < 480;
                            final buttons = [
                              OutlinedButton.icon(
                                onPressed: _isSubmitting
                                    ? null
                                    : () => _pickEvidence(ImageSource.camera),
                                icon: const Icon(Icons.camera_alt_outlined),
                                label: const Text('Camera'),
                              ),
                              OutlinedButton.icon(
                                onPressed: _isSubmitting
                                    ? null
                                    : () => _pickEvidence(ImageSource.gallery),
                                icon: const Icon(Icons.photo_library_outlined),
                                label: const Text('Photo gallery'),
                              ),
                              OutlinedButton.icon(
                                onPressed: _isSubmitting
                                    ? null
                                    : () => _pickEvidence(
                                          ImageSource.gallery,
                                          video: true,
                                        ),
                                icon: const Icon(Icons.video_library_outlined),
                                label: const Text('Choose video'),
                              ),
                            ];
                            if (vertical) {
                              return Column(
                                crossAxisAlignment: CrossAxisAlignment.stretch,
                                children: buttons
                                    .map((button) => Padding(
                                          padding:
                                              const EdgeInsets.only(bottom: 9),
                                          child: button,
                                        ))
                                    .toList(),
                              );
                            }
                            return Wrap(
                              spacing: 10,
                              runSpacing: 10,
                              children: buttons,
                            );
                          },
                        )
                      else
                        _EvidencePreview(
                          fileName: _evidence!.name,
                          preview: _evidencePreview,
                          onRemove: _isSubmitting ? null : _removeEvidence,
                          onReplace: _isSubmitting
                              ? null
                              : () => _pickEvidence(ImageSource.gallery),
                        ),
                      if (_isSubmitting) ...[
                        const SizedBox(height: 14),
                        const LinearProgressIndicator(),
                        const SizedBox(height: 5),
                        Text(
                          'Submitting report and evidence…',
                          textAlign: TextAlign.right,
                        ),
                      ],
                    ],
                  ),
                ),
                if (_errorMessage != null) ...[
                  const SizedBox(height: 14),
                  ErrorState(message: _errorMessage!),
                ],
                const SizedBox(height: 20),
                FilledButton.icon(
                  onPressed: _isSubmitting ? null : _submit,
                  icon: _isSubmitting
                      ? const SizedBox(
                          width: 18,
                          height: 18,
                          child: CircularProgressIndicator(
                            strokeWidth: 2,
                            color: Colors.white,
                          ),
                        )
                      : const Icon(Icons.send_rounded),
                  label: Text(
                    _isSubmitting
                        ? 'Submitting report…'
                        : _createdReportId == null
                            ? 'Submit report'
                            : 'Retry evidence upload',
                  ),
                ),
                const SizedBox(height: 6),
                const Text(
                  'Your report is submitted securely for review.',
                  textAlign: TextAlign.center,
                ),
              ],
            ),
          ),
        ),
      ),
      bottomNavigationBar: const AppNavigationBar(selectedRoute: '/report'),
    );
  }
}

class _EvidencePreview extends StatelessWidget {
  final String fileName;
  final Uint8List? preview;
  final VoidCallback? onRemove;
  final VoidCallback? onReplace;

  const _EvidencePreview({
    required this.fileName,
    required this.preview,
    required this.onRemove,
    required this.onReplace,
  });

  @override
  Widget build(BuildContext context) => Column(
        children: [
          if (preview != null)
            ClipRRect(
              borderRadius: BorderRadius.circular(16),
              child: Image.memory(
                preview!,
                height: 220,
                width: double.infinity,
                fit: BoxFit.cover,
              ),
            )
          else
            Container(
              height: 120,
              width: double.infinity,
              decoration: BoxDecoration(
                color: AppColors.sky.withValues(alpha: .11),
                borderRadius: BorderRadius.circular(16),
              ),
              child: const Icon(Icons.movie_outlined,
                  size: 48, color: AppColors.orange),
            ),
          const SizedBox(height: 12),
          Row(
            children: [
              const Icon(Icons.attach_file_rounded, size: 18),
              const SizedBox(width: 7),
              Expanded(child: Text(fileName, overflow: TextOverflow.ellipsis)),
              TextButton(onPressed: onReplace, child: const Text('Replace')),
              IconButton(
                tooltip: 'Remove evidence',
                onPressed: onRemove,
                icon: const Icon(Icons.delete_outline_rounded),
              ),
            ],
          ),
        ],
      );
}
