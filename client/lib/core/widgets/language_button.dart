import 'package:flutter/material.dart';

import '../localization/app_language.dart';
import '../theme/app_theme.dart';

/// The language picker: a globe icon with the current language's short
/// name, opening English / हिन्दी / मराठी. Sits in every portal header
/// next to sign-out, and on the sign-in screen.
class LanguageButton extends StatelessWidget {
  const LanguageButton({super.key, this.color});

  /// Icon and label colour; defaults to the header's muted ink.
  final Color? color;

  static const _short = {'en': 'EN', 'hi': 'हि', 'mr': 'म'};

  @override
  Widget build(BuildContext context) {
    final current = AppLanguage.instance.value;
    final fg = color ?? AppColors.inkMuted;
    return PopupMenuButton<String>(
      tooltip: tr('Language'),
      initialValue: current,
      onSelected: AppLanguage.instance.choose,
      itemBuilder: (_) => [
        for (final code in supportedLanguages)
          PopupMenuItem<String>(
            value: code,
            child: Row(
              children: [
                SizedBox(
                  width: 24,
                  child: code == current
                      ? const Icon(Icons.check, size: 18)
                      : null,
                ),
                const SizedBox(width: 8),
                Text(languageNames[code]!),
              ],
            ),
          ),
      ],
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 8),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.translate, size: 20, color: fg),
            const SizedBox(width: 4),
            Text(
              _short[current] ?? 'EN',
              style: TextStyle(color: fg, fontWeight: FontWeight.w600),
            ),
          ],
        ),
      ),
    );
  }
}
