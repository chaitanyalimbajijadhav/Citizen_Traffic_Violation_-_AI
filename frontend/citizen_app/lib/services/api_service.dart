import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';
import 'package:shared_preferences/shared_preferences.dart';

class ApiException extends FormatException {
  const ApiException(super.message);
}

class ApiService {
  static const bool mockMode = false;
  static const String baseUrl = 'http://127.0.0.1:8000';
  static const String _tokenKey = 'citizen_access_token';
  static final ApiService _instance = ApiService._internal();
  static String? accessToken;
  static Future<void> Function()? onAuthenticationExpired;

  factory ApiService() => _instance;

  ApiService._internal();

  SharedPreferences? _preferences;
  Future<void>? _initializing;

  Future<void> _ensureInitialized() {
    return _initializing ??= _loadToken();
  }

  Future<void> _loadToken() async {
    _preferences = await SharedPreferences.getInstance();
    accessToken = _preferences!.getString(_tokenKey);
  }

  void close() {}

  Future<String?> getToken() async {
    await _ensureInitialized();
    return accessToken;
  }

  Future<void> logout() async {
    await _ensureInitialized();
    accessToken = null;
    await _preferences!.remove(_tokenKey);
  }

  Map<String, String> get _authHeaders => {
        'Content-Type': 'application/json',
        if (accessToken != null && accessToken!.isNotEmpty)
          'Authorization': 'Bearer $accessToken',
      };

  Future<Map<String, dynamic>> _decode(
    http.Response response, {
    bool redirectOnUnauthorized = true,
  }) async {
    final data = jsonDecode(response.body);
    if (response.statusCode >= 200 && response.statusCode < 300) {
      return data is Map ? Map<String, dynamic>.from(data) : {};
    }
    if (response.statusCode == 401) {
      await logout();
      if (redirectOnUnauthorized) {
        await onAuthenticationExpired?.call();
      }
    }
    if (data is Map && data['detail'] is String) {
      throw ApiException(data['detail'] as String);
    }
    throw ApiException('Request failed (${response.statusCode}).');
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
    if (normalizedIdentifier.isEmpty || password.isEmpty) {
      throw const FormatException('Please enter valid credentials.');
    }
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/api/auth/login'),
        headers: const {'Content-Type': 'application/json'},
        body: jsonEncode({
          'identifier': normalizedIdentifier,
          'password': password,
        }),
      ).timeout(const Duration(seconds: 15));
      final data = await _decode(response, redirectOnUnauthorized: false);
      final token = data['access_token'];
      if (token is! String || token.isEmpty) {
        throw const ApiException(
          'The login response did not include an access token.',
        );
      }
      await _ensureInitialized();
      accessToken = token;
      await _preferences!.setString(_tokenKey, token);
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
    await _ensureInitialized();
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

  Future<Map<String, dynamic>> getMe() async {
    await _ensureInitialized();
    final response = await http.get(
      Uri.parse('$baseUrl/api/auth/me'),
      headers: _authHeaders,
    ).timeout(const Duration(seconds: 15));
    return _decode(response);
  }

  Future<Map<String, dynamic>> getCitizenProfile() async {
    await _ensureInitialized();
    final response = await http.get(
      Uri.parse('$baseUrl/api/citizens/me'),
      headers: _authHeaders,
    ).timeout(const Duration(seconds: 15));
    return _decode(response);
  }

  Future<Map<String, dynamic>> updateCitizenProfile(
    Map<String, dynamic> values,
  ) async {
    await _ensureInitialized();
    final response = await http.put(
      Uri.parse('$baseUrl/api/citizens/me'),
      headers: _authHeaders,
      body: jsonEncode(values),
    ).timeout(const Duration(seconds: 15));
    return _decode(response);
  }

  Future<Map<String, dynamic>> uploadEvidence({
    required int reportId,
    required String filename,
    required Uint8List bytes,
  }) async {
    await _ensureInitialized();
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

  Future<Map<String, dynamic>> getReports({
    int page = 1,
    int pageSize = 20,
  }) async {
    await _ensureInitialized();
    final response = await http.get(
      Uri.parse('$baseUrl/api/violations/my-reports').replace(
        queryParameters: {'page': '$page', 'page_size': '$pageSize'},
      ),
      headers: _authHeaders,
    ).timeout(const Duration(seconds: 15));
    return _decode(response);
  }

  Future<Map<String, dynamic>> getReport(int reportId) async {
    await _ensureInitialized();
    final response = await http.get(
      Uri.parse('$baseUrl/api/violations/$reportId'),
      headers: _authHeaders,
    ).timeout(const Duration(seconds: 15));
    return _decode(response);
  }
}
