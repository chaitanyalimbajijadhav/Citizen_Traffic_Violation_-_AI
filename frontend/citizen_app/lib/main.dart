import 'package:flutter/material.dart';

import 'screens/home_screen.dart';
import 'screens/login_screen.dart';
import 'screens/register_screen.dart';
import 'screens/report_screen.dart';
import 'screens/report_history_screen.dart';
import 'screens/profile_screen.dart';
import 'screens/traffic_safety_screen.dart';
import 'screens/help_support_screen.dart';
import 'screens/about_screen.dart';
import 'screens/notifications_screen.dart';
import 'services/api_service.dart';
import 'theme/app_theme.dart';

final _navigatorKey = GlobalKey<NavigatorState>();

void main() {
  ApiService.onAuthenticationExpired = () async {
    _navigatorKey.currentState?.pushNamedAndRemoveUntil(
      '/login',
      (_) => false,
    );
  };
  runApp(const CitizenApp());
}

class CitizenApp extends StatelessWidget {
  const CitizenApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Citizen Traffic Report',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.light,
      darkTheme: AppTheme.dark,
      themeMode: ThemeMode.light,
      navigatorKey: _navigatorKey,
      home: const AuthGate(),
      onGenerateRoute: (settings) {
        if (settings.name == null) return null;
        final page = routesForName(settings.name!);
        if (page == null) return null;
        final guardedPage = settings.name == '/login' ||
                settings.name == '/register'
            ? page
            : AuthenticatedRoute(child: page);
        return PageRouteBuilder<void>(
          settings: settings,
          pageBuilder: (context, animation, secondaryAnimation) =>
              guardedPage,
          transitionsBuilder: (context, animation, secondaryAnimation, child) =>
              FadeTransition(opacity: animation, child: child),
          transitionDuration: const Duration(milliseconds: 180),
        );
      },
    );
  }

  Widget? routesForName(String name) {
    switch (name) {
      case '/login':
        return const LoginScreen();
      case '/register':
        return const RegisterScreen();
      case '/home':
        return const HomeScreen();
      case '/report':
        return const ReportScreen();
      case '/history':
        return const ReportHistoryScreen();
      case '/profile':
        return const ProfileScreen();
      case '/safety':
        return const TrafficSafetyScreen();
      case '/help':
        return const HelpSupportScreen();
      case '/about':
        return const AboutScreen();
      case '/notifications':
        return const NotificationsScreen();
      default:
        return null;
    }
  }
}

class AuthGate extends StatefulWidget {
  const AuthGate({super.key});

  @override
  State<AuthGate> createState() => _AuthGateState();
}

class _AuthGateState extends State<AuthGate> {
  bool _checking = true;
  bool _authenticated = false;

  @override
  void initState() {
    super.initState();
    _checkSession();
  }

  Future<void> _checkSession() async {
    final token = await ApiService().getToken();
    var authenticated = token != null && token.isNotEmpty;
    if (authenticated) {
      try {
        await ApiService().getMe();
      } catch (_) {
        authenticated = (await ApiService().getToken())?.isNotEmpty ?? false;
      }
    }
    if (!mounted) return;
    setState(() {
      _authenticated = authenticated;
      _checking = false;
    });
    if (token == null && mounted) {
      _navigatorKey.currentState?.pushNamedAndRemoveUntil(
        '/login',
        (_) => false,
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_checking) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    return _authenticated ? const HomeScreen() : const LoginScreen();
  }
}

class AuthenticatedRoute extends StatefulWidget {
  final Widget child;

  const AuthenticatedRoute({super.key, required this.child});

  @override
  State<AuthenticatedRoute> createState() => _AuthenticatedRouteState();
}

class _AuthenticatedRouteState extends State<AuthenticatedRoute> {
  bool _checking = true;
  bool _authenticated = false;

  @override
  void initState() {
    super.initState();
    _checkToken();
  }

  Future<void> _checkToken() async {
    final token = await ApiService().getToken();
    if (!mounted) return;
    setState(() {
      _authenticated = token != null && token.isNotEmpty;
      _checking = false;
    });
    if (!_authenticated) {
      _navigatorKey.currentState?.pushNamedAndRemoveUntil(
        '/login',
        (_) => false,
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_checking || !_authenticated) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    return widget.child;
  }
}
