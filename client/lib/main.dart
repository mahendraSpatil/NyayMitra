import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:intl/intl.dart';

import 'core/config/api_config.dart';
import 'core/localization/app_language.dart';
import 'core/root_router.dart';
import 'core/theme/app_theme.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  // Loads date-formatting data for every language the app ships in, once,
  // at startup — DateFormat(pattern, locale) throws for a locale that
  // hasn't been initialized. Digits stay 0-9 in every language, the same
  // as FIR and section numbers on the papers.
  for (final code in supportedLanguages) {
    await initializeDateFormatting(code);
    DateFormat.useNativeDigitsByDefaultFor(code, false);
  }
  await AppLanguage.instance.load();
  Intl.defaultLocale = AppLanguage.instance.value;
  // Which backend to talk to — a server address saved in the app wins
  // over the build-time default (api_config.dart).
  await ServerConfig.load();
  // Pick up the server's current address before the first request
  // (it changes whenever the demo laptop's tunnel restarts). Never holds
  // the splash screen for more than a few seconds.
  await ServerConfig.refresh().timeout(
    const Duration(seconds: 6),
    onTimeout: () => false,
  );
  runApp(const NyayMitraApp());
}

class NyayMitraApp extends StatefulWidget {
  const NyayMitraApp({super.key});

  @override
  State<NyayMitraApp> createState() => _NyayMitraAppState();
}

class _NyayMitraAppState extends State<NyayMitraApp> {
  @override
  void initState() {
    super.initState();
    AppLanguage.instance.addListener(_onLanguageChanged);
  }

  @override
  void dispose() {
    AppLanguage.instance.removeListener(_onLanguageChanged);
    super.dispose();
  }

  void _onLanguageChanged() {
    Intl.defaultLocale = AppLanguage.instance.value;
    setState(() {});
    // Everything below re-reads tr() in place: no screen is reopened and
    // nothing typed or scrolled is lost.
    rebuildForLanguage(context);
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'NyayMitra AI',
      theme: AppTheme.light(),
      locale: Locale(AppLanguage.instance.value),
      supportedLocales: [for (final code in supportedLanguages) Locale(code)],
      localizationsDelegates: GlobalMaterialLocalizations.delegates,
      // Android 15+ draws the app behind the system navigation bar, so
      // lists ended under the phone's buttons. Keep every screen (and
      // its bottom sheets) above that bar.
      builder: (context, child) => ColoredBox(
        color: AppColors.background,
        child: SafeArea(
          top: false,
          left: false,
          right: false,
          child: child ?? const SizedBox.shrink(),
        ),
      ),
      home: const RootRouter(),
    );
  }
}
