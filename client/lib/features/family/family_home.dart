import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../../core/models/case.dart';
import '../../core/models/case_document.dart';
import '../../core/models/case_event.dart';
import '../../core/models/hearing.dart';
import '../../core/screens/case_detail_screen.dart';
import '../../core/services/auth_service.dart';
import '../../core/services/case_data_service.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/case_timeline.dart';
import '../../core/widgets/document_tile.dart';
import '../../core/widgets/nyaymitra_fab.dart';
import '../../core/widgets/portal_sign_out_button.dart';
import '../../core/widgets/stat_card.dart';
import '../../core/widgets/status_badge.dart';
import '../../core/widgets/upload_document_sheet.dart';
import '../chatbot/chat_sheet.dart';
import 'create_own_case_sheet.dart';
import 'family_strings.dart';
import 'redeem_invite_sheet.dart';
import '../../core/localization/app_language.dart';
import '../../core/widgets/language_button.dart';
import '../../core/services/case_service.dart';

class FamilyHome extends StatefulWidget {
  const FamilyHome({super.key});

  @override
  State<FamilyHome> createState() => _FamilyHomeState();
}

class _FamilyHomeState extends State<FamilyHome> {
  final _caseDataService = CaseDataService();

  // Created once, not inside build() — see the same note on
  // AdvocateHome/NgoHome: a fresh Stream instance per build() makes
  // StreamBuilder tear down and re-subscribe unnecessarily.
  late final String _uid = AuthService().currentUser?.uid ?? '';

  // Server-side scoped by familyUids — not a broader query filtered
  // client-side. A family user can only ever match cases that list their
  // own uid; there is no path here that reads other families' cases.
  late final Stream<List<Case>> _casesStream = _caseDataService.familyCases(
    _uid,
  );

  // Lazily created once the family's one case is known (unlike
  // _casesStream, theCase.id isn't available until the cases stream
  // itself delivers), then kept stable across rebuilds by guarding on
  // caseId — a fresh Stream instance per build() would tear down and
  // re-subscribe the WebSocket channel every time, the same problem the
  // other *Stream fields avoid by being late final.
  String? _caseScopedStreamsCaseId;
  Stream<List<Hearing>>? _hearingsStream;
  Stream<List<CaseEvent>>? _eventsStream;
  Stream<List<CaseDocument>>? _documentsStream;

  final _removedCaseIds = <String>{};
  bool _removing = false;

  /// A case the family created: deleted with everything in it. An
  /// advocate's case they joined: they stop following it, and the
  /// advocate's record stays (DELETE /cases/{id} decides which).
  Future<void> _removeCase(BuildContext context, Case theCase, bool selfManaged) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(
          selfManaged ? tr('Delete this case?') : tr('Remove this case?'),
          style: AppTextStyles.cardTitle,
        ),
        content: Text(
          selfManaged
              ? tr('This permanently deletes the case, its hearings, timeline and uploaded documents. This cannot be undone.')
              : tr("You will stop seeing this case. The advocate's record is not changed, and they can invite you again."),
          style: AppTextStyles.body,
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: Text(tr('Cancel')),
          ),
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: Text(
              selfManaged ? tr('Delete') : tr('Remove'),
              style: const TextStyle(color: AppColors.danger),
            ),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    setState(() => _removing = true);
    try {
      final action = await CaseService().removeCase(theCase.id);
      if (!mounted) return;
      setState(() {
        _removing = false;
        _removedCaseIds.add(theCase.id);
      });
      ScaffoldMessenger.of(this.context).showSnackBar(
        SnackBar(
          content: Text(
            action == 'left' ? tr('Case removed from your account.') : tr('Case deleted.'),
          ),
        ),
      );
    } catch (e) {
      if (!mounted) return;
      setState(() => _removing = false);
      ScaffoldMessenger.of(this.context).showSnackBar(
        SnackBar(content: Text(tr('Could not remove the case: {error}', {'error': tr('$e')}))),
      );
    }
  }

  void _ensureCaseScopedStreams(String caseId) {
    if (_caseScopedStreamsCaseId == caseId) return;
    _caseScopedStreamsCaseId = caseId;
    _hearingsStream = _caseDataService.caseHearings(caseId);
    _eventsStream = _caseDataService.caseEvents(caseId);
    _documentsStream = _caseDataService.caseDocuments(caseId);
  }

  @override
  Widget build(BuildContext context) {
    // AuthService().currentUser, not a stream: /me is the only source of
    // "my own profile" now, already loaded by the time RootRouter ever
    // shows this screen (it only does once AuthService reports a
    // signed-in user), so there's nothing to wait on here the way the
    // old Firestore-backed profile stream needed a StreamBuilder for.
    final locale = AppLanguage.instance.value;
    const strings = FamilyStrings();

    // The whole Scaffold (not just the body) is built inside the cases
    // StreamBuilder below: the FAB needs theCase.id to open a
    // case-scoped chat, and that's only available once the cases stream
    // has actually delivered data.
    return StreamBuilder<List<Case>>(
      stream: _casesStream,
      builder: (context, casesSnapshot) {
        if (casesSnapshot.connectionState == ConnectionState.waiting) {
          return _scaffold(
            context: context,
            strings: strings,
            locale: locale,
            caseId: null,
            body: const Center(child: CircularProgressIndicator()),
          );
        }
        if (casesSnapshot.hasError) {
          return _scaffold(
            context: context,
            strings: strings,
            locale: locale,
            caseId: null,
            body: Center(
              child: Text('${casesSnapshot.error}', style: AppTextStyles.body),
            ),
          );
        }

        // A case removed here disappears at once, even before the server's
        // live "cases changed" message refreshes the list.
        final cases = (casesSnapshot.data ?? const <Case>[])
            .where((c) => !_removedCaseIds.contains(c.id))
            .toList();
        if (cases.isEmpty) {
          return _scaffold(
            context: context,
            strings: strings,
            locale: locale,
            caseId: null,
            body: Center(
              child: Padding(
                padding: const EdgeInsets.all(24),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(strings.noCaseFound, style: AppTextStyles.body),
                    const SizedBox(height: 20),
                    FilledButton(
                      onPressed: () async {
                        await openRedeemInviteSheet(context, strings: strings);
                      },
                      child: Text(strings.joinCaseButtonLabel),
                    ),
                    const SizedBox(height: 12),
                    OutlinedButton(
                      onPressed: () async {
                        await openCreateOwnCaseSheet(context, strings: strings);
                      },
                      child: Text(strings.createOwnCaseButtonLabel),
                    ),
                  ],
                ),
              ),
            ),
          );
        }

        // Single-case layout, matching the design: a family account
        // maps to one undertrial's case in practice, and nothing
        // here asks for a multi-case switcher.
        final theCase = cases.first;
        final isSelfManaged =
            theCase.ownerType == 'family' && theCase.createdBy == _uid;
        _ensureCaseScopedStreams(theCase.id);

        return _scaffold(
          context: context,
          strings: strings,
          locale: locale,
          caseId: theCase.id,
          body: ListView(
            padding: const EdgeInsets.all(16),
            children: [
              _FamilyStatRow(
                strings: strings,
                locale: locale,
                theCase: theCase,
              ),
              const SizedBox(height: 20),
              _CaseSummaryCard(
                strings: strings,
                locale: locale,
                theCase: theCase,
              ),
              const SizedBox(height: 24),
              Text(
                strings.actionsSectionHeader,
                style: AppTextStyles.portalTitle,
              ),
              const SizedBox(height: 12),
              FilledButton.icon(
                icon: const Icon(Icons.upload_file),
                label: Text(strings.uploadButtonLabel),
                onPressed: () =>
                    openUploadDocumentSheet(context, caseId: theCase.id),
              ),
              if (isSelfManaged) ...[
                const SizedBox(height: 12),
                // Only for a case this family user created themselves
                // — hearings and invites for an advocate's case are
                // the advocate's to manage, this is the "no lawyer
                // yet" path from CreateOwnCaseSheet catching up to
                // itself: someone has to be able to add hearings and
                // invite the rest of the family, and here nobody but
                // the creator can be that person.
                OutlinedButton.icon(
                  icon: const Icon(Icons.event_note),
                  label: Text(tr('Manage Hearings & Invites')),
                  onPressed: () => Navigator.of(context).push(
                    MaterialPageRoute(
                      builder: (_) => CaseDetailScreen(caseId: theCase.id),
                    ),
                  ),
                ),
              ],
              const SizedBox(height: 24),
              Text(
                strings.caseTimelineSectionHeader,
                style: AppTextStyles.portalTitle,
              ),
              const SizedBox(height: 12),
              _CaseTimelineSection(
                hearingsStream: _hearingsStream!,
                eventsStream: _eventsStream!,
                locale: locale,
                strings: strings,
              ),
              const SizedBox(height: 24),
              Text(
                strings.documentsSectionHeader,
                style: AppTextStyles.portalTitle,
              ),
              const SizedBox(height: 12),
              _DocumentsSection(
                caseId: theCase.id,
                documentsStream: _documentsStream!,
                strings: strings,
                uid: _uid,
                managesCase: isSelfManaged,
              ),
              const SizedBox(height: 32),
              Center(
                child: TextButton.icon(
                  style: TextButton.styleFrom(foregroundColor: AppColors.danger),
                  onPressed: _removing
                      ? null
                      : () => _removeCase(context, theCase, isSelfManaged),
                  icon: Icon(isSelfManaged ? Icons.delete_outline : Icons.link_off),
                  label: Text(
                    isSelfManaged
                        ? tr('Delete this case')
                        : tr('Remove this case from my account'),
                  ),
                ),
              ),
              const SizedBox(height: 80),
            ],
          ),
        );
      },
    );
  }

  Widget _scaffold({
    required BuildContext context,
    required FamilyStrings strings,
    required String locale,
    required String? caseId,
    required Widget body,
  }) {
    return Scaffold(
      appBar: AppBar(
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(strings.portalTitle, style: AppTextStyles.portalTitle),
            Text(strings.portalSubtitle, style: AppTextStyles.portalSubtitle),
          ],
        ),
        actions: [
          const Icon(Icons.notifications_none, color: AppColors.ink),
          const SizedBox(width: 8),
          const LanguageButton(),
          const PortalSignOutButton(),
        ],
      ),
      floatingActionButton: NyayMitraFab(
        onPressed: () => showChatSheet(context, caseId: caseId),
      ),
      body: body,
    );
  }
}

/// The merged Case Timeline: hearings (from CaseDataService.caseHearings)
/// plus non-hearing milestones (caseEvents), in date order. Two separate
/// REST+WebSocket streams, not one combined endpoint — hearings and
/// case_events are different tables with different write paths
/// (backend/app/routers/v2/{hearings,case_events}.py), so merging them
/// is a client-side concern the same way the old cases.timeline array
/// never distinguished the two either.
class _CaseTimelineSection extends StatelessWidget {
  const _CaseTimelineSection({
    required this.hearingsStream,
    required this.eventsStream,
    required this.locale,
    required this.strings,
  });

  final Stream<List<Hearing>> hearingsStream;
  final Stream<List<CaseEvent>> eventsStream;
  final String locale;
  final FamilyStrings strings;

  @override
  Widget build(BuildContext context) {
    return StreamBuilder<List<Hearing>>(
      stream: hearingsStream,
      builder: (context, hearingsSnapshot) {
        return StreamBuilder<List<CaseEvent>>(
          stream: eventsStream,
          builder: (context, eventsSnapshot) {
            final waiting =
                hearingsSnapshot.connectionState == ConnectionState.waiting ||
                eventsSnapshot.connectionState == ConnectionState.waiting;
            if (waiting) {
              return const Card(
                child: Padding(
                  padding: EdgeInsets.all(24),
                  child: Center(child: CircularProgressIndicator()),
                ),
              );
            }

            final error = hearingsSnapshot.error ?? eventsSnapshot.error;
            if (error != null) {
              return Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Text(
                    tr('Could not load case activity: {error}', {'error': error}),
                    style: AppTextStyles.cardSubtitle.copyWith(
                      color: AppColors.accentRed,
                    ),
                  ),
                ),
              );
            }

            final entries = _mergedTimelineEntries(
              hearingsSnapshot.data ?? const <Hearing>[],
              eventsSnapshot.data ?? const <CaseEvent>[],
              locale,
            );

            // An empty bordered rectangle reads as a broken widget, not
            // as "nothing has happened on this case yet" — say so
            // directly instead of rendering CaseTimeline with zero
            // entries (which is just an empty Column).
            if (entries.isEmpty) {
              return Card(
                child: Padding(
                  padding: const EdgeInsets.all(16),
                  child: Text(
                    strings.noCaseActivity,
                    style: AppTextStyles.cardSubtitle,
                  ),
                ),
              );
            }

            return Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: CaseTimeline(entries: entries),
              ),
            );
          },
        );
      },
    );
  }
}

/// A family member could upload a document (the "Upload Case Document /
/// ID Proof" button above) but had no way to see what was actually
/// there — same DocumentTile CaseDetailScreen uses, same per-view
/// signed-URL mint, so a family member and their advocate see (and open)
/// documents through the exact same code path.
class _DocumentsSection extends StatelessWidget {
  const _DocumentsSection({
    required this.caseId,
    required this.documentsStream,
    required this.strings,
    required this.uid,
    required this.managesCase,
  });

  final String caseId;
  final Stream<List<CaseDocument>> documentsStream;
  final FamilyStrings strings;
  final String uid;

  /// The family created this case, so they may delete any document in it;
  /// otherwise only the ones they uploaded.
  final bool managesCase;

  @override
  Widget build(BuildContext context) {
    return StreamBuilder<List<CaseDocument>>(
      stream: documentsStream,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) {
          return const Padding(
            padding: EdgeInsets.symmetric(vertical: 24),
            child: Center(child: CircularProgressIndicator()),
          );
        }
        if (snapshot.hasError) {
          return Text(
            tr('Could not load documents: {error}', {'error': snapshot.error}),
            style: AppTextStyles.cardSubtitle.copyWith(
              color: AppColors.accentRed,
            ),
          );
        }

        final documents = snapshot.data ?? const <CaseDocument>[];
        if (documents.isEmpty) {
          return Text(
            strings.noDocumentsYet,
            style: AppTextStyles.cardSubtitle,
          );
        }

        return Column(
          children: [
            for (final document in documents)
              DocumentTile(
                caseId: caseId,
                document: document,
                canDelete: managesCase || document.uploadedBy == uid,
              ),
          ],
        );
      },
    );
  }
}

class _TimelineSource {
  const _TimelineSource({required this.title, this.date, required this.done});

  final String title;
  final DateTime? date;
  final bool done;
}

/// Chronological merge of hearings + case_events into CaseTimeline's
/// presentational shape. "Done" (filled dot) isn't purely the stored
/// status/done flag — a hearing already in the past reads as done even
/// if nobody went back and marked its status 'completed', and the same
/// for a case_event whose done flag was never explicitly set. Entries
/// with no date can't be placed chronologically, so they sort last
/// rather than arbitrarily first — matching the backend's NULLS LAST
/// ordering for case_events (app/routers/v2/case_events.py).
List<CaseTimelineEntry> _mergedTimelineEntries(
  List<Hearing> hearings,
  List<CaseEvent> events,
  String locale,
) {
  final dateFormat = DateFormat('d MMM yyyy', locale);
  final now = DateTime.now();

  final sources = <_TimelineSource>[
    for (final hearing in hearings)
      _TimelineSource(
        title: hearing.purpose.isEmpty ? tr('Hearing') : tr(hearing.purpose),
        date: hearing.date,
        done:
            hearing.status == 'completed' ||
            (hearing.date != null && hearing.date!.isBefore(now)),
      ),
    for (final event in events)
      _TimelineSource(
        title: tr(event.title),
        date: event.date,
        done: event.done || (event.date != null && event.date!.isBefore(now)),
      ),
  ];

  sources.sort((a, b) {
    if (a.date == null && b.date == null) return 0;
    if (a.date == null) return 1;
    if (b.date == null) return -1;
    return a.date!.compareTo(b.date!);
  });

  return sources
      .map(
        (source) => CaseTimelineEntry(
          title: source.title,
          dateLabel: source.date == null ? '' : dateFormat.format(source.date!),
          done: source.done,
        ),
      )
      .toList();
}

class _FamilyStatRow extends StatelessWidget {
  const _FamilyStatRow({
    required this.strings,
    required this.locale,
    required this.theCase,
  });

  final FamilyStrings strings;
  final String locale;
  final Case theCase;

  @override
  Widget build(BuildContext context) {
    final dateFormat = DateFormat('MMM d', locale);

    return Row(
      children: [
        Expanded(
          child: StatCard(
            icon: Icons.event,
            accentColor: AppColors.accentRed,
            value: theCase.nextHearingDate == null
                ? '—'
                : dateFormat.format(theCase.nextHearingDate!),
            caption: strings.statNextHearing,
          ),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: StatCard(
            icon: Icons.balance,
            accentColor: AppColors.ink,
            value: theCase.displayStage,
            caption: strings.statCurrentStage,
          ),
        ),
        const SizedBox(width: 12),
        Expanded(
          child: StatCard(
            icon: Icons.folder_outlined,
            accentColor: AppColors.info,
            value: '${theCase.documentCount}',
            caption: strings.statDocumentsUploaded,
          ),
        ),
      ],
    );
  }
}

class _CaseSummaryCard extends StatelessWidget {
  const _CaseSummaryCard({
    required this.strings,
    required this.locale,
    required this.theCase,
  });

  final FamilyStrings strings;
  final String locale;
  final Case theCase;

  @override
  Widget build(BuildContext context) {
    final dateFormat = DateFormat('MMM d, yyyy', locale);

    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                const CircleAvatar(
                  backgroundColor: AppColors.background,
                  foregroundColor: AppColors.ink,
                  child: Icon(Icons.person_outline),
                ),
                const SizedBox(width: 12),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        theCase.undertrialName,
                        style: AppTextStyles.cardTitle,
                      ),
                      const SizedBox(height: 2),
                      Text(
                        tr('FIR: {fir} | {court}', {'fir': theCase.firNumber, 'court': theCase.court}),
                        style: AppTextStyles.cardSubtitle,
                      ),
                    ],
                  ),
                ),
                StatusBadge(
                  label: strings.activeCaseBadge,
                  tone: StatusTone.success,
                ),
              ],
            ),
            const Divider(height: 28),
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        strings.legalRepresentativeLabel,
                        style: AppTextStyles.cardSubtitle,
                      ),
                      const SizedBox(height: 2),
                      Text(
                        theCase.advocateName,
                        style: AppTextStyles.cardTitle,
                      ),
                    ],
                  ),
                ),
                _HearingPill(
                  label: strings.hearingPillLabel,
                  text: theCase.nextHearingDate == null
                      ? strings.noHearingScheduled
                      : dateFormat.format(theCase.nextHearingDate!),
                ),
              ],
            ),
          ],
        ),
      ),
    );
  }
}

/// Not a StatusBadge: this pill highlights a value (the hearing date),
/// it doesn't convey a status/tone, so stretching StatusBadge's meaning
/// for a one-off visual match isn't the right call the way extending it
/// with a new tone was in Phase 5.
class _HearingPill extends StatelessWidget {
  const _HearingPill({required this.label, required this.text});

  final String label;
  final String text;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
      decoration: BoxDecoration(
        color: AppColors.ink,
        borderRadius: BorderRadius.circular(10),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          const Icon(Icons.calendar_today, size: 14, color: AppColors.surface),
          const SizedBox(width: 6),
          Text(
            '$label: $text',
            style: AppTextStyles.badgeLabel.copyWith(color: AppColors.surface),
          ),
        ],
      ),
    );
  }
}
