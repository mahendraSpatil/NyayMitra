import 'package:flutter/material.dart';

import '../../core/services/auth_service.dart';
import '../../core/localization/app_language.dart';

/// Shown when a signed-in user's GET /me response carries no recognized
/// `role` (see RootRouter) — the backend is the source of truth for role
/// now, read fresh on every sign-in/session-restore, so this genuinely
/// means the account hasn't been provisioned rather than a stale-token
/// false positive.
class NotProvisionedScreen extends StatelessWidget {
  const NotProvisionedScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24),
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text(
                tr('Account not provisioned'),
                style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
              ),
              const SizedBox(height: 12),
              Text(
                tr('This account has no assigned role yet. Ask an administrator to provision your access.'),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 24),
              OutlinedButton(
                onPressed: () => AuthService().signOut(),
                child: Text(tr('Sign out')),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
