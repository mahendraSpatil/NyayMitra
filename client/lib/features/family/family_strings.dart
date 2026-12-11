import '../../core/localization/app_language.dart';

/// Every fixed UI string the Family Portal shows, translated by tr()
/// (Hindi and Marathi tables in core/localization/). Dynamic case content
/// (advocate name, court, FIR number) is shown as entered.
class FamilyStrings {
  const FamilyStrings();

  String get portalTitle => tr('Family Portal');
  String get portalSubtitle => tr('Case & Hearing Tracker');
  String get statNextHearing => tr('Next Hearing');
  String get statCurrentStage => tr('Current Stage');
  String get statDocumentsUploaded => tr('Documents Uploaded');
  String get activeCaseBadge => tr('Active Case');
  String get legalRepresentativeLabel => tr('Legal Representative');
  String get hearingPillLabel => tr('Hearing');
  String get noHearingScheduled => tr('No hearing scheduled');
  String get actionsSectionHeader => tr('Actions & Submissions');
  String get uploadButtonLabel => tr('Upload Case Document / ID Proof');
  String get caseTimelineSectionHeader => tr('Case Timeline');
  String get noCaseActivity => tr('No case activity recorded yet.');
  String get documentsSectionHeader => tr('Documents');
  String get noDocumentsYet => tr('No documents yet.');
  String get noCaseFound => tr('No case found.');
  String get joinCaseButtonLabel => tr('Have an invite code? Join a case');
  String get redeemInviteDialogTitle => tr('Join a Case');
  String get redeemInviteFieldLabel => tr('Enter invite code');
  String get redeemInviteSubmitLabel => tr('Join');
  String get createOwnCaseButtonLabel => tr("Don't have a lawyer yet? Track a case yourself");
  String get createOwnCaseTitle => tr('Track a Case Yourself');
  String get createOwnCaseDisclaimer => tr('This is a personal record for your own use, not an official court record — NyayMitra does not pull this from any court system. It only shows what you enter. If you get a lawyer later, they can send you an invite code to switch to their case record instead.');
  String get createOwnCaseNameFieldLabel => tr("Undertrial's name");
  String get createOwnCaseSubmitLabel => tr('Start Tracking');
}
