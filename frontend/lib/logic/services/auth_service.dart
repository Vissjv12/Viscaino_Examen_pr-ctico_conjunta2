import '../../data/models/app_user.dart';
import '../../data/network/api_client.dart';
import '../results/operation_result.dart';
import '../session/session_manager.dart';
import '../validators/auth_validator.dart';

/// Servicio de autenticación conectado a FastAPI (`/api/auth/login` y `/api/auth/register`).
/// [AUTENTICACIÓN] Recibe el JWT firmado desde el backend y lo guarda en SessionManager.
class AuthService {
  AuthService({
    required ApiClient apiClient,
    SessionManager? sessionManager,
  })  : _apiClient = apiClient,
        _sessionManager = sessionManager ?? SessionManager.instance;

  final ApiClient _apiClient;
  final SessionManager _sessionManager;

  Future<OperationResult<AppUser>> login({
    required String email,
    required String password,
  }) async {
    final normalizedEmail = email.trim();
    final normalizedPassword = password.trim();

    if (normalizedEmail.isEmpty) {
      return OperationResult<AppUser>.failure(
        message: 'Ingrese el correo electrónico.',
      );
    }

    if (normalizedPassword.isEmpty) {
      return OperationResult<AppUser>.failure(
        message: 'Ingrese la contraseña.',
      );
    }

    if (!AuthValidator.isValidEmail(normalizedEmail)) {
      return OperationResult<AppUser>.failure(
        message: 'Ingrese un correo electrónico válido.',
      );
    }

    try {
      final response = await _apiClient.post(
        '/api/auth/login',
        authenticated: false,
        body: {
          'email': normalizedEmail,
          'password': normalizedPassword,
        },
      ) as Map<String, dynamic>;

      final token = response['access_token'].toString();
      final userMap = Map<String, dynamic>.from(response['user'] as Map);
      final user = AppUser(
        id: userMap['id'].toString(),
        email: userMap['email'].toString(),
        passwordHash: '',
        passwordSalt: '',
        role: userMap['role'].toString(),
      );

      _sessionManager.login(user, accessToken: token);

      return OperationResult<AppUser>.success(
        message: 'Inicio de sesión exitoso (JWT activo).',
        data: user,
      );
    } on ApiException catch (e) {
      return OperationResult<AppUser>.failure(message: e.message);
    } catch (e) {
      return OperationResult<AppUser>.failure(
        message: 'No se pudo conectar con el servidor: $e',
      );
    }
  }

  /// Bloqueado en el modo distribuido: el backend exige JWT para todas las rutas protegidas.
  Future<OperationResult<AppUser>> loginAsGuest() async {
    return OperationResult<AppUser>.failure(
      message: 'El acceso sin cuenta está deshabilitado: inicia sesión con tu correo y contraseña.',
    );
  }

  Future<OperationResult<AppUser>> register({
    required String email,
    required String password,
  }) async {
    final normalizedEmail = email.trim();
    final normalizedPassword = password.trim();

    if (normalizedEmail.isEmpty || normalizedPassword.isEmpty) {
      return OperationResult<AppUser>.failure(
        message: 'Todos los campos son obligatorios.',
      );
    }

    if (!AuthValidator.isValidEmail(normalizedEmail)) {
      return OperationResult<AppUser>.failure(
        message: 'El formato del correo electrónico no es válido.',
      );
    }

    if (!AuthValidator.isValidPassword(normalizedPassword)) {
      return OperationResult<AppUser>.failure(
        message: 'La contraseña debe tener al menos 6 caracteres.',
      );
    }

    try {
      final response = await _apiClient.post(
        '/api/auth/register',
        authenticated: false,
        body: {
          'email': normalizedEmail,
          'password': normalizedPassword,
          'role': 'Emprendedor',
        },
      ) as Map<String, dynamic>;

      final token = response['access_token'].toString();
      final userMap = Map<String, dynamic>.from(response['user'] as Map);
      final newUser = AppUser(
        id: userMap['id'].toString(),
        email: userMap['email'].toString(),
        passwordHash: '',
        passwordSalt: '',
        role: userMap['role'].toString(),
      );

      _sessionManager.login(newUser, accessToken: token);

      return OperationResult<AppUser>.success(
        message: 'Cuenta creada con éxito (JWT activo).',
        data: newUser,
      );
    } on ApiException catch (e) {
      return OperationResult<AppUser>.failure(message: e.message);
    } catch (e) {
      return OperationResult<AppUser>.failure(
        message: 'No se pudo crear la cuenta: $e',
      );
    }
  }

  Future<bool> hasRegisteredUser() async => false;

  OperationResult<void> logout() {
    if (!_sessionManager.isAuthenticated) {
      return OperationResult<void>.failure(
        message: 'No existe una sesión activa.',
      );
    }

    _sessionManager.logout();

    return OperationResult<void>.success(
      message: 'Sesión cerrada correctamente.',
    );
  }

  bool get isAuthenticated => _sessionManager.isAuthenticated;

  AppUser? get currentUser => _sessionManager.currentUser;
}
