import 'package:flutter/widgets.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import 'translations_hi.dart';
import 'translations_mr.dart';

/// The languages the app's screens come in. English is the source text;
/// Hindi and Marathi are full translations (translations_hi.dart,
/// translations_mr.dart). Chat answers follow the same choice: the server
/// translates them with Bhashini.
const supportedLanguages = ['en', 'hi', 'mr'];

/// What the language picker shows for each code, in that language's own
/// script, so a reader can find theirs without reading English.
const languageNames = {'en': 'English', 'hi': 'हिन्दी', 'mr': 'मराठी'};

/// The app's current language. One for the whole app: chosen on the
/// sign-in screen or from any portal's header, saved on this phone, and
/// otherwise taken from the account's preferred language.
class AppLanguage extends ValueNotifier<String> {
  AppLanguage._() : super('en');

  static final instance = AppLanguage._();

  static const _storage = FlutterSecureStorage();
  static const _key = 'nyaymitra_language';

  /// True once the person picked a language on this phone, so the
  /// account's preferred language no longer overrides it.
  bool _chosenHere = false;

  Future<void> load() async {
    try {
      final saved = await _storage.read(key: _key);
      if (saved != null && supportedLanguages.contains(saved)) {
        _chosenHere = true;
        value = saved;
      }
    } catch (_) {
      // Storage unavailable (some test hosts): stay on English.
    }
  }

  /// Called after sign-in with the account's preferred language. Only
  /// used until the person picks one on this phone.
  void adoptAccountLanguage(String? code) {
    if (_chosenHere || code == null) return;
    if (supportedLanguages.contains(code)) value = code;
  }

  Future<void> choose(String code) async {
    if (!supportedLanguages.contains(code)) return;
    _chosenHere = true;
    value = code;
    try {
      await _storage.write(key: _key, value: code);
    } catch (_) {}
  }
}

/// Translates [english] into the current language. [english] is the
/// English text exactly as shown, and also the key into the Hindi and
/// Marathi tables; `{name}` placeholders are filled from [args]. A string
/// with no translation falls back to English, never to a blank, and
/// test/translations_test.dart fails the build if any tr() text is
/// missing from either table.
String tr(String english, [Map<String, Object?> args = const {}]) {
  final table = switch (AppLanguage.instance.value) {
    'hi' => translationsHi,
    'mr' => translationsMr,
    _ => const <String, String>{},
  };
  var text = table[english];
  if (text == null || text.isEmpty) text = english;
  args.forEach((name, v) => text = text!.replaceAll('{$name}', '${v ?? ''}'));
  return text!;
}

/// Rebuilds every widget below [context] after a language change, so
/// text from tr() (including const widgets and model labels) updates in
/// place without losing navigation or scroll state.
void rebuildForLanguage(BuildContext context) {
  void mark(Element el) {
    el.markNeedsBuild();
    el.visitChildren(mark);
  }

  (context as Element).visitChildren(mark);
}
