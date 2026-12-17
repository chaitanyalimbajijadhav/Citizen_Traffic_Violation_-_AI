import 'package:flutter/material.dart';

import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/app_widgets.dart';

class RegisterScreen extends StatefulWidget {
  const RegisterScreen({super.key});

  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _confirmationController = TextEditingController();
  bool _obscurePassword = true;
  bool _obscureConfirmation = true;
  bool _isLoading = false;
  String? _errorMessage;

  @override
  void dispose() {
    _nameController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    _confirmationController.dispose();
    super.dispose();
  }

  Future<void> _handleRegistration() async {
    if (_isLoading || !_formKey.currentState!.validate()) return;

    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      await ApiService().register(
        name: _nameController.text,
        email: _emailController.text,
        password: _passwordController.text,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content:
              Text('Account created. Sign in with your email and password.'),
        ),
      );
      Navigator.pushNamedAndRemoveUntil(context, '/login', (_) => false);
    } on ApiException catch (error) {
      if (mounted) setState(() => _errorMessage = error.message);
    } catch (_) {
      if (mounted) {
        setState(() =>
            _errorMessage = 'Unable to create account. Please try again.');
      }
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(
          leading: IconButton(
            tooltip: 'Back to login',
            onPressed: () => Navigator.pushNamedAndRemoveUntil(
                context, '/login', (_) => false),
            icon: const Icon(Icons.arrow_back_rounded),
          ),
          title: const Text('Create your account'),
        ),
        body: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 1050),
                child: LayoutBuilder(
                  builder: (context, constraints) {
                    final desktop = constraints.maxWidth >= 760;
                    final form = _RegistrationForm(
                      formKey: _formKey,
                      nameController: _nameController,
                      emailController: _emailController,
                      passwordController: _passwordController,
                      confirmationController: _confirmationController,
                      obscurePassword: _obscurePassword,
                      obscureConfirmation: _obscureConfirmation,
                      isLoading: _isLoading,
                      errorMessage: _errorMessage,
                      onTogglePassword: () =>
                          setState(() => _obscurePassword = !_obscurePassword),
                      onToggleConfirmation: () => setState(
                          () => _obscureConfirmation = !_obscureConfirmation),
                      onPasswordChanged: () => setState(() {}),
                      onSubmit: _handleRegistration,
                    );
                    if (!desktop) return form;
                    return Row(
                      crossAxisAlignment: CrossAxisAlignment.center,
                      children: [
                        const Expanded(child: _RegistrationVisual()),
                        const SizedBox(width: 34),
                        SizedBox(width: 460, child: form),
                      ],
                    );
                  },
                ),
              ),
            ),
          ),
        ),
      );
}

class _RegistrationVisual extends StatelessWidget {
  const _RegistrationVisual();

  @override
  Widget build(BuildContext context) => Container(
        constraints: const BoxConstraints(minHeight: 540),
        padding: const EdgeInsets.all(38),
        decoration: BoxDecoration(
          gradient: const LinearGradient(
            colors: [AppColors.navy, Color(0xFF21415A), AppColors.sky],
            begin: Alignment.topLeft,
            end: Alignment.bottomRight,
          ),
          borderRadius: BorderRadius.circular(30),
        ),
        child: const Column(
          mainAxisAlignment: MainAxisAlignment.center,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            BrandMark(size: 60),
            SizedBox(height: 32),
            Text(
              'Be part of safer roads.',
              style: TextStyle(
                color: Colors.white,
                fontSize: 38,
                height: 1.12,
                fontWeight: FontWeight.w800,
              ),
            ),
            SizedBox(height: 15),
            Text(
              'Create a citizen account to report incidents and keep track of their progress.',
              style:
                  TextStyle(color: Colors.white70, fontSize: 16, height: 1.5),
            ),
            SizedBox(height: 30),
            Row(
              children: [
                Icon(Icons.verified_user_outlined, color: Color(0xFFBDEBFF)),
                SizedBox(width: 10),
                Expanded(
                  child: Text(
                    'Your details are sent securely to the reporting service.',
                    style: TextStyle(color: Colors.white70),
                  ),
                ),
              ],
            ),
          ],
        ),
      );
}

class _RegistrationForm extends StatelessWidget {
  final GlobalKey<FormState> formKey;
  final TextEditingController nameController;
  final TextEditingController emailController;
  final TextEditingController passwordController;
  final TextEditingController confirmationController;
  final bool obscurePassword;
  final bool obscureConfirmation;
  final bool isLoading;
  final String? errorMessage;
  final VoidCallback onTogglePassword;
  final VoidCallback onToggleConfirmation;
  final VoidCallback onPasswordChanged;
  final VoidCallback onSubmit;

  const _RegistrationForm({
    required this.formKey,
    required this.nameController,
    required this.emailController,
    required this.passwordController,
    required this.confirmationController,
    required this.obscurePassword,
    required this.obscureConfirmation,
    required this.isLoading,
    required this.errorMessage,
    required this.onTogglePassword,
    required this.onToggleConfirmation,
    required this.onPasswordChanged,
    required this.onSubmit,
  });

  @override
  Widget build(BuildContext context) => AppPanel(
        padding: const EdgeInsets.all(26),
        child: Form(
          key: formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              Text('Join the community',
                  style: Theme.of(context).textTheme.headlineMedium),
              const SizedBox(height: 6),
              const Text('Your email address will be your login username.'),
              const SizedBox(height: 22),
              TextFormField(
                controller: nameController,
                textCapitalization: TextCapitalization.words,
                textInputAction: TextInputAction.next,
                decoration: const InputDecoration(
                  labelText: 'Full name',
                  prefixIcon: Icon(Icons.person_outline_rounded),
                ),
                validator: (value) => value == null || value.trim().isEmpty
                    ? 'Please enter your name'
                    : null,
              ),
              const SizedBox(height: 13),
              TextFormField(
                controller: emailController,
                keyboardType: TextInputType.emailAddress,
                textInputAction: TextInputAction.next,
                decoration: const InputDecoration(
                  labelText: 'Email address',
                  prefixIcon: Icon(Icons.email_outlined),
                ),
                validator: (value) {
                  final email = value?.trim() ?? '';
                  if (email.isEmpty) return 'Please enter your email address';
                  if (!RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]+$').hasMatch(email)) {
                    return 'Please enter a valid email address';
                  }
                  return null;
                },
              ),
              const SizedBox(height: 13),
              TextFormField(
                controller: passwordController,
                obscureText: obscurePassword,
                textInputAction: TextInputAction.next,
                decoration: InputDecoration(
                  labelText: 'Password',
                  prefixIcon: const Icon(Icons.lock_outline_rounded),
                  suffixIcon: IconButton(
                    tooltip:
                        obscurePassword ? 'Show password' : 'Hide password',
                    onPressed: onTogglePassword,
                    icon: Icon(obscurePassword
                        ? Icons.visibility_outlined
                        : Icons.visibility_off_outlined),
                  ),
                ),
                onChanged: (_) {
                  onPasswordChanged();
                  formKey.currentState?.validate();
                },
                validator: (value) {
                  if (value == null || value.isEmpty) {
                    return 'Please enter a password';
                  }
                  if (value.length < 8) return 'Use at least 8 characters';
                  return null;
                },
              ),
              const SizedBox(height: 8),
              _PasswordGuidance(password: passwordController.text),
              const SizedBox(height: 13),
              TextFormField(
                controller: confirmationController,
                obscureText: obscureConfirmation,
                decoration: InputDecoration(
                  labelText: 'Confirm password',
                  prefixIcon: const Icon(Icons.lock_reset_rounded),
                  suffixIcon: IconButton(
                    tooltip:
                        obscureConfirmation ? 'Show password' : 'Hide password',
                    onPressed: onToggleConfirmation,
                    icon: Icon(obscureConfirmation
                        ? Icons.visibility_outlined
                        : Icons.visibility_off_outlined),
                  ),
                ),
                validator: (value) {
                  if (value == null || value.isEmpty) {
                    return 'Please confirm your password';
                  }
                  if (value != passwordController.text) {
                    return 'Passwords do not match';
                  }
                  return null;
                },
              ),
              if (errorMessage != null) ...[
                const SizedBox(height: 13),
                ErrorState(message: errorMessage!),
              ],
              const SizedBox(height: 18),
              FilledButton.icon(
                onPressed: isLoading ? null : onSubmit,
                icon: isLoading
                    ? const SizedBox(
                        width: 18,
                        height: 18,
                        child: CircularProgressIndicator(
                          strokeWidth: 2,
                          color: Colors.white,
                        ),
                      )
                    : const Icon(Icons.person_add_alt_1_rounded),
                label: Text(isLoading ? 'Creating account…' : 'Create account'),
              ),
              const SizedBox(height: 10),
              TextButton(
                onPressed: () => Navigator.pushNamedAndRemoveUntil(
                  context,
                  '/login',
                  (_) => false,
                ),
                child: const Text('Already registered? Back to Login'),
              ),
            ],
          ),
        ),
      );
}

class _PasswordGuidance extends StatelessWidget {
  final String password;
  const _PasswordGuidance({required this.password});

  @override
  Widget build(BuildContext context) {
    final lengthOkay = password.length >= 8;
    return Row(
      children: [
        Icon(
          lengthOkay ? Icons.check_circle : Icons.info_outline,
          size: 16,
          color: lengthOkay ? AppColors.success : AppColors.muted,
        ),
        const SizedBox(width: 7),
        Text(
          'Use at least 8 characters',
          style: TextStyle(
            color: lengthOkay ? AppColors.success : AppColors.muted,
            fontSize: 12,
          ),
        ),
      ],
    );
  }
}
