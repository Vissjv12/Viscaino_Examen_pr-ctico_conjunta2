import 'dart:convert';
import 'package:http/http.dart' as http;

import '../../logic/session/session_manager.dart';

/// Excepción tipada para errores devueltos por el backend FastAPI.
/// [EXCEPCIONES] Muestra al usuario el mensaje controlado del servidor.
class ApiException implements Exception {
  ApiException({
    required this.statusCode,
    required this.message,
    this.errorCode = 'API_ERROR',
  });

  final int statusCode;
  final String message;
  final String errorCode;

  @override
  String toString() => message;
}

/// Cliente HTTP centralizado para comunicarse con PaperBoost API.
///
/// [SOLID - S] Única responsabilidad: transporte HTTP, serialización JSON y
/// adjuntar el token JWT (`Authorization: Bearer <token>`) en cada solicitud.
class ApiClient {
  ApiClient({
    String? baseUrl,
    http.Client? httpClient,
  })  : _baseUrl = baseUrl ??
            const String.fromEnvironment(
              'API_BASE_URL',
              defaultValue: '',
            ),
        _httpClient = httpClient ?? http.Client();

  final String _baseUrl;
  final http.Client _httpClient;

  Uri _buildUri(String path, [Map<String, String>? queryParameters]) {
    final fullPath = '$_baseUrl$path';
    final uri = Uri.parse(fullPath);
    if (queryParameters == null || queryParameters.isEmpty) {
      return uri;
    }
    return uri.replace(queryParameters: queryParameters);
  }

  Map<String, String> _buildHeaders({bool authenticated = true}) {
    final headers = <String, String>{
      'Content-Type': 'application/json',
      'Accept': 'application/json',
    };
    // [AUTENTICACIÓN] Adjunta el JWT almacenado en SessionManager
    final token = SessionManager.instance.accessToken;
    if (authenticated && token != null && token.isNotEmpty) {
      headers['Authorization'] = 'Bearer $token';
    }
    return headers;
  }

  Future<dynamic> get(
    String path, {
    Map<String, String>? queryParameters,
    bool authenticated = true,
  }) async {
    final response = await _httpClient.get(
      _buildUri(path, queryParameters),
      headers: _buildHeaders(authenticated: authenticated),
    );
    return _handleResponse(response);
  }

  Future<dynamic> post(
    String path, {
    Map<String, dynamic>? body,
    bool authenticated = true,
  }) async {
    final response = await _httpClient.post(
      _buildUri(path),
      headers: _buildHeaders(authenticated: authenticated),
      body: body != null ? jsonEncode(body) : null,
    );
    return _handleResponse(response);
  }

  Future<dynamic> put(
    String path, {
    Map<String, dynamic>? body,
    bool authenticated = true,
  }) async {
    final response = await _httpClient.put(
      _buildUri(path),
      headers: _buildHeaders(authenticated: authenticated),
      body: body != null ? jsonEncode(body) : null,
    );
    return _handleResponse(response);
  }

  Future<dynamic> delete(
    String path, {
    bool authenticated = true,
  }) async {
    final response = await _httpClient.delete(
      _buildUri(path),
      headers: _buildHeaders(authenticated: authenticated),
    );
    return _handleResponse(response);
  }

  dynamic _handleResponse(http.Response response) {
    final decoded = response.body.isNotEmpty
        ? jsonDecode(utf8.decode(response.bodyBytes))
        : null;

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return decoded;
    }

    if (decoded is Map<String, dynamic>) {
      throw ApiException(
        statusCode: response.statusCode,
        errorCode: decoded['error_code']?.toString() ?? 'HTTP_${response.statusCode}',
        message: decoded['message']?.toString() ??
            decoded['detail']?.toString() ??
            'Error en el servidor (${response.statusCode}).',
      );
    }

    throw ApiException(
      statusCode: response.statusCode,
      message: 'Error de comunicación con el servidor (${response.statusCode}).',
    );
  }
}
