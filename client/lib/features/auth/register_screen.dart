import 'package:flutter/material.dart';

import '../../core/models/user_profile.dart';
import '../../core/services/auth_service.dart';
import '../../core/localization/app_language.dart';
import '../../core/widgets/language_button.dart';

/// Self-service account creation. Deliberately does not sign the caller
/// in on success (see AuthService.register) — shows a confirmation and
/// pops back to SignInScreen instead.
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
  final _authService = AuthService();

  UserRole _role = UserRole.family;
  bool _isSubmitting = false;
  String? _errorMessage;

  @override
  void dispose() {
    _nameController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() {
      _isSubmitting = true;
      _errorMessage = null;
    });

    try {
      await _authService.register(
        email: _emailController.text.trim(),
        password: _passwordController.text,
        displayName: _nameController.text.trim(),
        role: roleToApiValue(_role),
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(tr('Account created. Sign in to continue.'))),
      );
      Navigator.of(context).pop();
    } on AuthServiceException catch (e) {
      setState(() => _errorMessage = tr(e.message));
    } catch (_) {
      if (mounted) {
        setState(
          () => _errorMessage =
              tr("Can't reach the server right now. It may be switched off or restarting — try again in a minute."),
        );
      }
    } finally {
      if (mounted) setState(() => _isSubmitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(tr('Create account')),
        actions: const [LanguageButton(), SizedBox(width: 8)],
      ),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 360),
            child: Form(
              key: _formKey,
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  TextFormField(
                    controller: _nameController,
                    decoration: InputDecoration(labelText: tr('Full name')),
                    validator: (value) =>
                        (value == null || value.trim().isEmpty)
                        ? tr('Enter your name')
                        : null,
                  ),
                  const SizedBox(height: 16),
                  TextFormField(
                    controller: _emailController,
                    keyboardType: TextInputType.emailAddress,
                    decoration: InputDecoration(labelText: tr('Email')),
                    validator: (value) =>
                        (value == null || value.trim().isEmpty)
                        ? tr('Enter your email')
                        : null,
                  ),
                  const SizedBox(height: 16),
                  TextFormField(
                    controller: _passwordController,
                    obscureText: true,
                    decoration: InputDecoration(
                      labelText: tr('Password'),
                      helperText: tr('At least 12 characters'),
                    ),
                    validator: (value) {
                      if (value == null || value.isEmpty) {
                        return tr('Enter a password');
                      }
                      if (value.length < 12) {
                        return tr('Must be at least 12 characters');
                      }
                      return null;
                    },
                  ),
                  const SizedBox(height: 20),
                  Text(
                    tr('I am registering as'),
                    style: TextStyle(fontWeight: FontWeight.w600),
                  ),
                  const SizedBox(height: 8),
                  SegmentedButton<UserRole>(
                    segments: [
                      ButtonSegment(
                        value: UserRole.advocate,
                        label: Text(tr('Advocate')),
                      ),
                      ButtonSegment(value: UserRole.ngo, label: Text(tr('NGO'))),
                      ButtonSegment(
                        value: UserRole.family,
                        label: Text(tr('Family')),
                      ),
                    ],
                    selected: {_role},
                    onSelectionChanged: (selection) =>
                        setState(() => _role = selection.first),
                  ),
                  const SizedBox(height: 8),
                  Text(
                    tr("Roles here are self-declared. NyayMitra does not verify advocate or NGO status, or confirm anyone's professional credentials."),
                    style: Theme.of(context).textTheme.bodySmall?.copyWith(
                      color: Theme.of(context).colorScheme.outline,
                    ),
                  ),
                  if (_errorMessage != null) ...[
                    const SizedBox(height: 16),
                    Text(
                      _errorMessage!,
                      style: TextStyle(
                        color: Theme.of(context).colorScheme.error,
                      ),
                    ),
                  ],
                  const SizedBox(height: 24),
                  FilledButton(
                    onPressed: _isSubmitting ? null : _submit,
                    child: _isSubmitting
                        ? const SizedBox(
                            height: 20,
                            width: 20,
                            child: CircularProgressIndicator(strokeWidth: 2),
                          )
                        : Text(tr('Create account')),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
