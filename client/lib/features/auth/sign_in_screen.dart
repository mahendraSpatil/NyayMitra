import 'package:flutter/foundation.dart' show kDebugMode;
import 'package:flutter/material.dart';

import '../../core/config/api_config.dart';
import '../../core/services/auth_service.dart';
import '../../core/widgets/server_settings_dialog.dart';
import 'register_screen.dart';
import '../../core/localization/app_language.dart';
import '../../core/widgets/language_button.dart';

class SignInScreen extends StatefulWidget {
  const SignInScreen({super.key});

  @override
  State<SignInScreen> createState() => _SignInScreenState();
}

class _SignInScreenState extends State<SignInScreen> {
  final _formKey = GlobalKey<FormState>();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _authService = AuthService();

  bool _isSubmitting = false;
  String? _errorMessage;

  @override
  void dispose() {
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
      await _authService.signIn(
        email: _emailController.text.trim(),
        password: _passwordController.text,
      );
      // RootRouter's userChanges listener takes it from here.
    } on AuthServiceException catch (e) {
      // e.message is already the backend's own detail text (e.g.
      // "Invalid email or password") — no need to guess a nicer string
      // client-side when the server already returns a display-ready one.
      setState(() => _errorMessage = tr(e.message));
    } catch (_) {
      // Network failure (server down, wrong address, no internet) — the
      // http client throws, not AuthServiceException. Say what to check
      // instead of failing silently.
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
      // Server choice is automatic (api_config.dart). The manual override
      // exists only in debug builds, for development — the release app
      // never asks anyone for a server address.
      appBar: !kDebugMode
          ? null
          : AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        actions: [
          IconButton(
            tooltip: 'Server',
            icon: const Icon(Icons.dns_outlined),
            onPressed: () async {
              await showServerSettingsDialog(context);
              if (mounted) setState(() {});
            },
          ),
        ],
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
                  const Align(
                    alignment: Alignment.centerRight,
                    child: LanguageButton(),
                  ),
                  const SizedBox(height: 8),
                  const Text(
                    'NyayMitra AI',
                    textAlign: TextAlign.center,
                    style: TextStyle(fontSize: 24, fontWeight: FontWeight.bold),
                  ),
                  const SizedBox(height: 32),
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
                    decoration: InputDecoration(labelText: tr('Password')),
                    validator: (value) => (value == null || value.isEmpty)
                        ? tr('Enter your password')
                        : null,
                    onFieldSubmitted: (_) => _submit(),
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
                        : Text(tr('Sign in')),
                  ),
                  const SizedBox(height: 12),
                  TextButton(
                    onPressed: () => Navigator.of(context).push(
                      MaterialPageRoute(builder: (_) => const RegisterScreen()),
                    ),
                    child: Text(tr("Don't have an account? Register")),
                  ),
                  if (kDebugMode) ...[
                    const SizedBox(height: 8),
                    Text(
                      'Server: ${Uri.tryParse(ServerConfig.current)?.host ?? ServerConfig.current}'
                      '${ServerConfig.isManual ? ' (set by hand)' : ' (automatic)'}',
                      textAlign: TextAlign.center,
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                  ],
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
