import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';

class ApiService {
  static const bool mockMode = false;
  static const String baseUrl = 'http://127.0.0.1:8000';
  static String? accessToken;

  void close() {}

  Map<String, String> get _authHeaders => {
        'Content-Type': 'application/json',
        if (accessToken != null) 'Authorization': 'Bearer $accessToken',
      };

  Future<Map<String, dynamic>> _decode(http.Response response) async {
    final data = jsonDecode(response.body);
    if (response.statusCode >= 200 && response.statusCode < 300) {
      return data is Map ? Map<String, dynamic>.from(data) : {};
    }
    if (data is Map && data['detail'] is String) {
      throw FormatException(data['detail'] as String);
    }
    throw FormatException('Request failed (${response.statusCode}).');
  }

  Future<Map<String, dynamic>> register({
    required String name,
    required String email,
    required String password,
  }) async {
    final response = await http.post(
      Uri.parse('$baseUrl/api/auth/register'),
      headers: const {'Content-Type': 'application/json'},
      body: jsonEncode({'name': name, 'email': email, 'password': password}),
    ).timeout(const Duration(seconds: 15));
    return _decode(response);
  }

  Future<Map<String, dynamic>> login({
    required String identifier,
    required String password,
  }) async {
    final normalizedIdentifier = identifier.trim();
    final normalizedPassword = password.trim();
    if (normalizedIdentifier.isEmpty || normalizedPassword.isEmpty) {
      throw const FormatException('Please enter valid credentials.');
    }
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/api/auth/login'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({
          'username': normalizedIdentifier,
          'password': normalizedPassword,
        }),
      ).timeout(const Duration(seconds: 15));
      final data = await _decode(response);
      accessToken = data['access_token'] as String?;
      return data;
    } catch (error) {
      if (error is FormatException) rethrow;
      throw const FormatException('Unable to connect to the backend.');
    }
  }

  Future<Map<String, dynamic>> createReport({
    required String vehicleNumber,
    required String violationType,
    required String description,
    required double latitude,
    required double longitude,
    required String locationAddress,
  }) async {
    final response = await http.post(
      Uri.parse('$baseUrl/api/violations'),
      headers: _authHeaders,
      body: jsonEncode({
        'vehicle_number': vehicleNumber,
        'violation_type': violationType,
        'description': description,
        'latitude': latitude,
        'longitude': longitude,
        'location_address': locationAddress,
      }),
    ).timeout(const Duration(seconds: 15));
    return _decode(response);
  }

  Future<Map<String, dynamic>> uploadEvidence({
    required int reportId,
    required String filename,
    required Uint8List bytes,
  }) async {
    final request = http.MultipartRequest(
      'POST',
      Uri.parse('$baseUrl/api/evidence/reports/$reportId'),
    );
    if (accessToken != null) {
      request.headers['Authorization'] = 'Bearer $accessToken';
    }
    var safeFilename = filename.trim();
    if (safeFilename.isEmpty || !safeFilename.contains('.')) {
      safeFilename = 'capture.jpg';
    }
    final lowerName = safeFilename.toLowerCase();
    MediaType mediaType;
    if (lowerName.endsWith('.png')) {
      mediaType = MediaType('image', 'png');
    } else if (lowerName.endsWith('.jpg') || lowerName.endsWith('.jpeg')) {
      mediaType = MediaType('image', 'jpeg');
    } else if (lowerName.endsWith('.webp')) {
      mediaType = MediaType('image', 'webp');
    } else if (lowerName.endsWith('.mp4')) {
      mediaType = MediaType('video', 'mp4');
    } else if (lowerName.endsWith('.mov')) {
      mediaType = MediaType('video', 'quicktime');
    } else if (lowerName.endsWith('.avi')) {
      mediaType = MediaType('video', 'x-msvideo');
    } else {
      safeFilename = 'capture.jpg';
      mediaType = MediaType('image', 'jpeg');
    }
    request.files.add(http.MultipartFile.fromBytes(
      'file',
      bytes,
      filename: safeFilename,
      contentType: mediaType,
    ));
    final streamed = await request.send().timeout(const Duration(seconds: 60));
    final response = await http.Response.fromStream(streamed);
    return _decode(response);
  }

  Future<Map<String, dynamic>> getReports() async {
    final response = await http.get(
      Uri.parse('$baseUrl/api/violations/my-reports?page=1&page_size=100'),
      headers: _authHeaders,
    ).timeout(const Duration(seconds: 15));
    return _decode(response);
  }

  Future<Map<String, dynamic>> getReport(int reportId) async {
    final response = await http.get(
      Uri.parse('$baseUrl/api/violations/$reportId'),
      headers: _authHeaders,
    ).timeout(const Duration(seconds: 15));
    return _decode(response);
  }
}
