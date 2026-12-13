import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';

import '../services/api_service.dart';

class ReportScreen extends StatefulWidget {
  const ReportScreen({super.key});

  @override
  State<ReportScreen> createState() => _ReportScreenState();
}

class _ReportScreenState extends State<ReportScreen> {
  final _formKey = GlobalKey<FormState>();
  final _vehicleController = TextEditingController();
  final _addressController = TextEditingController(text: 'Pune, Maharashtra');
  final _descriptionController = TextEditingController();
  final _latitudeController = TextEditingController(text: '18.5204');
  final _longitudeController = TextEditingController(text: '73.8567');
  String _category = 'NO_HELMET';
  XFile? _media;
  Uint8List? _mediaBytes;
  bool _isSubmitting = false;
  String? _error;

  final _categories = const [
    'NO_HELMET',
    'TRIPLE_RIDING',
    'WRONG_SIDE',
    'MOBILE_PHONE',
    'NO_SEATBELT',
  ];

  @override
  void dispose() {
    _vehicleController.dispose();
    _addressController.dispose();
    _descriptionController.dispose();
    _latitudeController.dispose();
    _longitudeController.dispose();
    super.dispose();
  }

  Future<void> _pick(ImageSource source, {bool video = false}) async {
    final picker = ImagePicker();
    final file = video
        ? await picker.pickVideo(source: source)
        : await picker.pickImage(source: source, imageQuality: 90);
    if (file == null) return;
    final bytes = await file.readAsBytes();
    setState(() {
      _media = file;
      _mediaBytes = bytes;
      _error = null;
    });
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    if (_media == null || _mediaBytes == null) {
      setState(() => _error = 'Please capture or upload photo/video evidence.');
      return;
    }
    setState(() {
      _isSubmitting = true;
      _error = null;
    });
    try {
      final service = ApiService();
      final report = await service.createReport(
        vehicleNumber: _vehicleController.text,
        violationType: _category,
        description: _descriptionController.text,
        latitude: double.parse(_latitudeController.text),
        longitude: double.parse(_longitudeController.text),
        locationAddress: _addressController.text,
      );
      final reportId = report['id'] as int;
      await service.uploadEvidence(
        reportId: reportId,
        filename: _media!.name,
        bytes: _mediaBytes!,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Report and evidence submitted successfully')),
      );
      Navigator.pushReplacementNamed(context, '/history');
    } catch (error) {
      setState(() => _error = error is FormatException ? error.message : 'Submission failed. Please try again.');
    } finally {
      if (mounted) setState(() => _isSubmitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Report Violation')),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(20),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                TextFormField(
                  controller: _vehicleController,
                  textCapitalization: TextCapitalization.characters,
                  decoration: const InputDecoration(labelText: 'Vehicle Number', hintText: 'MH12AB1234'),
                  validator: (value) => value == null || value.trim().isEmpty ? 'Vehicle number is required' : null,
                ),
                const SizedBox(height: 14),
                DropdownButtonFormField<String>(
                  initialValue: _category,
                  decoration: const InputDecoration(labelText: 'Violation Category'),
                  items: _categories.map((value) => DropdownMenuItem(value: value, child: Text(value))).toList(),
                  onChanged: (value) => setState(() => _category = value ?? _category),
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _addressController,
                  decoration: const InputDecoration(labelText: 'Location Address'),
                  validator: (value) => value == null || value.trim().isEmpty ? 'Location is required' : null,
                ),
                const SizedBox(height: 14),
                Row(children: [
                  Expanded(child: TextFormField(
                    controller: _latitudeController,
                    keyboardType: const TextInputType.numberWithOptions(decimal: true, signed: true),
                    decoration: const InputDecoration(labelText: 'Latitude'),
                  )),
                  const SizedBox(width: 12),
                  Expanded(child: TextFormField(
                    controller: _longitudeController,
                    keyboardType: const TextInputType.numberWithOptions(decimal: true, signed: true),
                    decoration: const InputDecoration(labelText: 'Longitude'),
                  )),
                ]),
                const SizedBox(height: 10),
                OutlinedButton.icon(
                  onPressed: () {
                    _latitudeController.text = '18.5204';
                    _longitudeController.text = '73.8567';
                    _addressController.text = 'Pune, Maharashtra';
                  },
                  icon: const Icon(Icons.location_on_outlined),
                  label: const Text('Use Pune Demo Location'),
                ),
                const SizedBox(height: 14),
                TextFormField(
                  controller: _descriptionController,
                  maxLines: 4,
                  decoration: const InputDecoration(labelText: 'Description'),
                  validator: (value) => value == null || value.trim().isEmpty ? 'Description is required' : null,
                ),
                const SizedBox(height: 14),
                Wrap(spacing: 10, runSpacing: 10, children: [
                  FilledButton.icon(
                    onPressed: () => _pick(ImageSource.camera),
                    icon: const Icon(Icons.camera_alt),
                    label: const Text('Capture Photo'),
                  ),
                  OutlinedButton.icon(
                    onPressed: () => _pick(ImageSource.gallery),
                    icon: const Icon(Icons.photo),
                    label: const Text('Upload Photo'),
                  ),
                  OutlinedButton.icon(
                    onPressed: () => _pick(ImageSource.gallery, video: true),
                    icon: const Icon(Icons.videocam),
                    label: const Text('Upload Video'),
                  ),
                ]),
                if (_media != null) ...[
                  const SizedBox(height: 12),
                  Container(
                    width: double.infinity,
                    constraints: const BoxConstraints(minHeight: 90),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(color: Colors.white, borderRadius: BorderRadius.circular(14)),
                    child: Row(children: [
                      if (_mediaBytes != null &&
                          !_media!.name.toLowerCase().endsWith('.mp4') &&
                          !_media!.name.toLowerCase().endsWith('.mov') &&
                          !_media!.name.toLowerCase().endsWith('.avi'))
                        Image.memory(_mediaBytes!, width: 90, height: 90, fit: BoxFit.cover)
                      else
                        const Icon(Icons.attach_file, size: 42),
                      const SizedBox(width: 12),
                      Expanded(child: Text(_media!.name, overflow: TextOverflow.ellipsis)),
                      IconButton(onPressed: () => setState(() {_media = null; _mediaBytes = null;}), icon: const Icon(Icons.close)),
                    ]),
                  ),
                ],
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  Text(_error!, style: const TextStyle(color: Colors.red)),
                ],
                const SizedBox(height: 20),
                SizedBox(
                  width: double.infinity,
                  height: 52,
                  child: FilledButton(
                    onPressed: _isSubmitting ? null : _submit,
                    child: _isSubmitting
                        ? const CircularProgressIndicator(strokeWidth: 2)
                        : const Text('Submit Report'),
                  ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
