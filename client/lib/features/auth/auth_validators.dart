import '../../core/localization/app_language.dart';

/// Same rules as the server's register check (backend/app/routers/auth.py
/// `_check_email_and_name`), so a swapped name and email are caught on the
/// phone before anything is sent. The server still checks: this is only
/// the quick feedback.
final _email = RegExp(r'^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$');

String? validateEmail(String? value) {
  final v = (value ?? '').trim();
  if (v.isEmpty) return tr('Enter your email');
  if (v.length > 254 || !_email.hasMatch(v)) {
    return tr('Enter a valid email address.');
  }
  return null;
}

String? validateFullName(String? value) {
  final v = (value ?? '').trim();
  if (v.isEmpty) return tr('Enter your name');
  final hasLetter = v.runes.any(
    (r) => RegExp(r'\p{L}', unicode: true).hasMatch(String.fromCharCode(r)),
  );
  if (v.length < 2 || v.length > 80 || v.contains('@') || !hasLetter) {
    return tr('Enter your full name (not an email address).');
  }
  return null;
}
