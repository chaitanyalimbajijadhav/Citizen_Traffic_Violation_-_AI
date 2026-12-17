import 'package:flutter/material.dart';

import '../models/user_model.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/app_widgets.dart';

class ProfileScreen extends StatefulWidget {
  const ProfileScreen({super.key});

  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  final _api = ApiService();
  final _phone = TextEditingController();
  final _address = TextEditingController();
  final _city = TextEditingController();
  final _state = TextEditingController();
  final _pincode = TextEditingController();
  bool _loading = true;
  bool _saving = false;
  String? _error;
  String? _message;
  UserModel? _user;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await _api.getCitizenProfile();
      final user = Map<String, dynamic>.from(data['user'] as Map);
      final profile = Map<String, dynamic>.from(data['profile'] as Map);
      if (!mounted) return;
      setState(() {
        _user = UserModel.fromMap(user);
        _phone.text = user['phone_number']?.toString() ?? '';
        _address.text = profile['address']?.toString() ?? '';
        _city.text = profile['city']?.toString() ?? '';
        _state.text = profile['state']?.toString() ?? '';
        _pincode.text = profile['pincode']?.toString() ?? '';
      });
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _error = error.message);
    } catch (error) {
      if (!mounted) return;
      setState(
        () => _error =
            'Unable to load your profile. Check your connection and try again.',
      );
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _save() async {
    setState(() {
      _saving = true;
      _message = null;
      _error = null;
    });
    try {
      await _api.updateCitizenProfile({
        'phone_number': _phone.text.trim(),
        'address': _address.text.trim(),
        'city': _city.text.trim(),
        'state': _state.text.trim(),
        'pincode': _pincode.text.trim().isEmpty ? null : _pincode.text.trim(),
      });
      if (!mounted) return;
      setState(() => _message = 'Profile updated.');
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Profile updated successfully.')),
      );
    } on ApiException catch (error) {
      if (!mounted) return;
      setState(() => _error = error.message);
    } catch (error) {
      if (!mounted) return;
      setState(
        () => _error =
            'Unable to save your profile. Check your connection and try again.',
      );
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _logout() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Sign out?'),
        content:
            const Text('You will need to sign in again to view your reports.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(context, false),
            child: const Text('Stay signed in'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(context, true),
            child: const Text('Sign out'),
          ),
        ],
      ),
    );
    if (confirmed != true) return;
    await _api.logout();
    if (!mounted) return;
    Navigator.pushNamedAndRemoveUntil(context, '/login', (_) => false);
  }

  @override
  void dispose() {
    _phone.dispose();
    _address.dispose();
    _city.dispose();
    _state.dispose();
    _pincode.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(
          title: const Text('My Profile'),
          actions: [
            IconButton(
              tooltip: 'Sign out',
              onPressed: _logout,
              icon: const Icon(Icons.logout_rounded),
            ),
          ],
        ),
        body: _loading
            ? const AppPageFrame(child: LoadingCards(count: 4))
            : _error != null && _user == null
                ? AppPageFrame(
                    child: Center(
                      child: ErrorState(message: _error!, onRetry: _load),
                    ),
                  )
                : AppPageFrame(
                    child: ListView(
                      children: [
                        _ProfileHero(user: _user),
                        const SizedBox(height: 22),
                        const SectionHeader(
                          title: 'Citizen information',
                          subtitle:
                              'Update the details supported by your profile.',
                        ),
                        const SizedBox(height: 12),
                        AppPanel(
                          child: Column(
                            children: [
                              LayoutBuilder(
                                builder: (context, constraints) {
                                  final sideBySide = constraints.maxWidth > 680;
                                  final name = _ReadOnlyField(
                                    label: 'Full name',
                                    value: _user?.name ?? '',
                                    icon: Icons.person_outline_rounded,
                                  );
                                  final email = _ReadOnlyField(
                                    label: 'Email',
                                    value: _user?.email ?? '',
                                    icon: Icons.email_outlined,
                                  );
                                  if (!sideBySide) {
                                    return Column(
                                      children: [
                                        name,
                                        const SizedBox(height: 13),
                                        email,
                                      ],
                                    );
                                  }
                                  return Row(
                                    children: [
                                      Expanded(child: name),
                                      const SizedBox(width: 14),
                                      Expanded(child: email),
                                    ],
                                  );
                                },
                              ),
                              const SizedBox(height: 14),
                              LayoutBuilder(
                                builder: (context, constraints) {
                                  final sideBySide = constraints.maxWidth > 680;
                                  final phone = TextField(
                                    controller: _phone,
                                    keyboardType: TextInputType.phone,
                                    decoration: const InputDecoration(
                                      labelText: 'Phone number',
                                      prefixIcon: Icon(Icons.phone_outlined),
                                    ),
                                  );
                                  final pincode = TextField(
                                    controller: _pincode,
                                    keyboardType: TextInputType.number,
                                    decoration: const InputDecoration(
                                      labelText: 'Pincode',
                                      prefixIcon: Icon(
                                          Icons.markunread_mailbox_outlined),
                                    ),
                                  );
                                  if (!sideBySide) {
                                    return Column(
                                      children: [
                                        phone,
                                        const SizedBox(height: 13),
                                        pincode,
                                      ],
                                    );
                                  }
                                  return Row(
                                    children: [
                                      Expanded(child: phone),
                                      const SizedBox(width: 14),
                                      Expanded(child: pincode),
                                    ],
                                  );
                                },
                              ),
                              const SizedBox(height: 13),
                              TextField(
                                controller: _address,
                                maxLines: 2,
                                decoration: const InputDecoration(
                                  labelText: 'Address',
                                  prefixIcon: Icon(Icons.home_outlined),
                                  alignLabelWithHint: true,
                                ),
                              ),
                              const SizedBox(height: 13),
                              LayoutBuilder(
                                builder: (context, constraints) {
                                  final sideBySide = constraints.maxWidth > 680;
                                  final city = TextField(
                                    controller: _city,
                                    decoration: const InputDecoration(
                                      labelText: 'City',
                                      prefixIcon:
                                          Icon(Icons.location_city_outlined),
                                    ),
                                  );
                                  final state = TextField(
                                    controller: _state,
                                    decoration: const InputDecoration(
                                      labelText: 'State',
                                      prefixIcon: Icon(Icons.map_outlined),
                                    ),
                                  );
                                  if (!sideBySide) {
                                    return Column(
                                      children: [
                                        city,
                                        const SizedBox(height: 13),
                                        state,
                                      ],
                                    );
                                  }
                                  return Row(
                                    children: [
                                      Expanded(child: city),
                                      const SizedBox(width: 14),
                                      Expanded(child: state),
                                    ],
                                  );
                                },
                              ),
                              if (_message != null) ...[
                                const SizedBox(height: 13),
                                const Row(
                                  children: [
                                    Icon(Icons.check_circle,
                                        color: AppColors.success, size: 18),
                                    SizedBox(width: 8),
                                    Text('Profile updated.'),
                                  ],
                                ),
                              ],
                              if (_error != null) ...[
                                const SizedBox(height: 13),
                                ErrorState(message: _error!),
                              ],
                              const SizedBox(height: 18),
                              SizedBox(
                                width: double.infinity,
                                child: FilledButton.icon(
                                  onPressed: _saving ? null : _save,
                                  icon: _saving
                                      ? const SizedBox(
                                          width: 18,
                                          height: 18,
                                          child: CircularProgressIndicator(
                                            strokeWidth: 2,
                                            color: Colors.white,
                                          ),
                                        )
                                      : const Icon(Icons.save_outlined),
                                  label: Text(
                                      _saving ? 'Saving…' : 'Save changes'),
                                ),
                              ),
                            ],
                          ),
                        ),
                        const SizedBox(height: 18),
                        OutlinedButton.icon(
                          onPressed: _logout,
                          icon: const Icon(Icons.logout_rounded),
                          label: const Text('Sign out'),
                        ),
                      ],
                    ),
                  ),
        bottomNavigationBar: const AppNavigationBar(selectedRoute: '/profile'),
      );
}

class _ProfileHero extends StatelessWidget {
  final UserModel? user;
  const _ProfileHero({required this.user});

  @override
  Widget build(BuildContext context) {
    final name = user?.name.trim();
    return Container(
      padding: const EdgeInsets.all(24),
      decoration: BoxDecoration(
        gradient: const LinearGradient(
          colors: [AppColors.navy, Color(0xFF21415A), AppColors.sky],
          begin: Alignment.centerLeft,
          end: Alignment.bottomRight,
        ),
        borderRadius: BorderRadius.circular(24),
      ),
      child: Row(
        children: [
          CircleAvatar(
            radius: 32,
            backgroundColor: Colors.white.withValues(alpha: .16),
            child: Text(
              (name?.isNotEmpty ?? false) ? name![0].toUpperCase() : 'C',
              style: const TextStyle(
                color: Colors.white,
                fontSize: 24,
                fontWeight: FontWeight.w800,
              ),
            ),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  user?.name ?? 'Citizen',
                  style: Theme.of(context)
                      .textTheme
                      .titleLarge
                      ?.copyWith(color: Colors.white),
                ),
                const SizedBox(height: 4),
                Text(
                  user?.email ?? '',
                  style: const TextStyle(color: Colors.white70),
                ),
              ],
            ),
          ),
          const Icon(Icons.verified_user_outlined, color: Colors.white70),
        ],
      ),
    );
  }
}

class _ReadOnlyField extends StatelessWidget {
  final String label;
  final String value;
  final IconData icon;

  const _ReadOnlyField({
    required this.label,
    required this.value,
    required this.icon,
  });

  @override
  Widget build(BuildContext context) => InputDecorator(
        decoration: InputDecoration(
          labelText: label,
          prefixIcon: Icon(icon),
        ),
        child: Text(value.isEmpty ? 'Not provided' : value),
      );
}
