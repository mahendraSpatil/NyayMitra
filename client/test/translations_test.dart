import 'dart:io';

import 'package:client/core/localization/app_language.dart';
import 'package:client/core/localization/server_texts.dart';
import 'package:client/core/localization/translations_hi.dart';
import 'package:client/core/localization/translations_mr.dart';
import 'package:flutter_test/flutter_test.dart';

/// Every tr('...') literal in lib/, with comments stripped. A key built
/// at run time (tr('$e') for a server message) is skipped here; those
/// messages are listed in serverTexts instead.
List<String> _trKeysInSource() {
  final pattern = RegExp(
    r'''\btr\(\s*(?:'((?:[^'\\\n]|\\.)*)'|"((?:[^"\\\n]|\\.)*)")\s*[,)]''',
  );
  final keys = <String>{};
  for (final entity in Directory('lib').listSync(recursive: true)) {
    if (entity is! File || !entity.path.endsWith('.dart')) continue;
    if (entity.path.contains('translations_')) continue;
    final source = entity
        .readAsStringSync()
        .replaceAll(RegExp(r'^\s*//.*$', multiLine: true), '');
    for (final m in pattern.allMatches(source)) {
      final raw = m.group(1) ?? m.group(2)!;
      if (raw.contains(r'$')) continue;
      keys.add(raw.replaceAll(r"\'", "'").replaceAll(r'\"', '"'));
    }
  }
  return keys.toList();
}

Set<String> _placeholders(String s) =>
    RegExp(r'\{\w+\}').allMatches(s).map((m) => m.group(0)!).toSet();

void main() {
  final keys = {..._trKeysInSource(), ...serverTexts};

  test('found the app text (sanity check on the scan itself)', () {
    expect(keys.length, greaterThan(250));
    expect(keys, contains('Sign in'));
    expect(keys, contains('State vs. {name}'));
  });

  for (final (name, table) in [
    ('Hindi', translationsHi),
    ('Marathi', translationsMr),
  ]) {
    test('$name has every string, with the same {placeholders}', () {
      final missing = [for (final k in keys) if (!table.containsKey(k)) k];
      expect(missing, isEmpty, reason: 'No $name for: $missing');
      final empty = [
        for (final k in keys)
          if ((table[k] ?? '').trim().isEmpty) k,
      ];
      expect(empty, isEmpty, reason: 'Empty $name for: $empty');
      final wrong = [
        for (final k in keys)
          if (table.containsKey(k) &&
              !setEquals(_placeholders(k), _placeholders(table[k]!)))
            k,
      ];
      expect(wrong, isEmpty, reason: '$name placeholders differ: $wrong');
    });

    test('$name is in Devanagari, not left in English', () {
      final latinOnly = [
        for (final k in keys)
          if (table.containsKey(k) &&
              !RegExp(r'[ऀ-ॿ]').hasMatch(table[k]!))
            k,
      ];
      // Only bare names/codes may stay Latin.
      expect(latinOnly, isEmpty, reason: 'Not translated: $latinOnly');
    });
  }

  group('tr()', () {
    tearDown(() => AppLanguage.instance.value = 'en');

    test('English is the key itself, with placeholders filled', () {
      AppLanguage.instance.value = 'en';
      expect(tr('State vs. {name}', {'name': 'Ramesh'}), 'State vs. Ramesh');
    });

    test('follows the chosen language', () {
      AppLanguage.instance.value = 'hi';
      expect(tr('Sign in'), 'साइन इन करें');
      expect(tr('State vs. {name}', {'name': 'Ramesh'}), 'राज्य बनाम Ramesh');
      AppLanguage.instance.value = 'mr';
      expect(tr('Sign in'), 'साइन इन करा');
      expect(tr('Section {value}', {'value': '379 IPC'}), 'कलम 379 IPC');
    });

    test('unknown text falls back to English, never blank', () {
      AppLanguage.instance.value = 'mr';
      expect(tr('District Court Pune'), 'District Court Pune');
    });

    test('the account language applies until one is picked here', () async {
      AppLanguage.instance.value = 'en';
      AppLanguage.instance.adoptAccountLanguage('mr');
      expect(AppLanguage.instance.value, 'mr');
      AppLanguage.instance.adoptAccountLanguage('xx');
      expect(AppLanguage.instance.value, 'mr');
    });
  });
}

bool setEquals(Set<String> a, Set<String> b) =>
    a.length == b.length && a.containsAll(b);
