import '../../data/models/app_user.dart';

/// Singleton encargado de mantener la sesión activa y el token JWT en memoria.
class SessionManager {
  SessionManager();

  SessionManager._internal();

  static final SessionManager _instance = SessionManager._internal();

  static SessionManager get instance => _instance;

  AppUser? _currentUser;
  String? _accessToken;

  AppUser? get currentUser => _currentUser;

  String? get accessToken => _accessToken;

  bool get isAuthenticated => _currentUser != null && _accessToken != null;

  void login(AppUser user, {String? accessToken}) {
    _currentUser = user;
    _accessToken = accessToken;
  }

  void logout() {
    _currentUser = null;
    _accessToken = null;
  }

  void clear() {
    _currentUser = null;
    _accessToken = null;
  }
}
