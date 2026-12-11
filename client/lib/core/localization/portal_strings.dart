import 'app_language.dart';

/// Strings for widgets shared across all three portals (PortalSignOutButton).
class PortalStrings {
  const PortalStrings();

  String get signOutTooltip => tr('Sign out');
  String get signOutDialogTitle => tr('Sign out?');
  String get signOutDialogMessage => tr("You'll need to sign in again to continue.");
  String get signOutDialogCancel => tr('Cancel');
  String get signOutDialogConfirm => tr('Sign out');
}
