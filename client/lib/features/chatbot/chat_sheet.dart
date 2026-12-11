import 'dart:convert';

import 'package:flutter/material.dart';

import '../../core/models/case.dart';
import '../../core/models/case_document.dart';
import '../../core/models/chat_message.dart';
import '../../core/services/api_client.dart';
import '../../core/services/document_opener.dart';
import '../../core/theme/app_theme.dart';
import '../../core/widgets/upload_document_sheet.dart';
import '../../core/widgets/verification_tag.dart';
import 'chat_service.dart';
import '../../core/localization/app_language.dart';
import '../../core/widgets/language_button.dart';

/// Opens the AI Legal Assistant sheet, reachable via NyayMitraFab on every
/// portal. A DraggableScrollableSheet, not a fixed-height dialog, so it can
/// be dragged to expand/collapse like the reference design.
///
/// [caseId] is optional. Family Portal always has exactly one case and
/// passes it. Advocate/NGO portals have no single "current case", so the
/// sheet lets them pick which of their cases the questions are about (or
/// none, for a general question) — without a case the model sees no
/// documents at all.
Future<void> showChatSheet(BuildContext context, {String? caseId}) {
  return showModalBottomSheet(
    context: context,
    isScrollControlled: true,
    backgroundColor: Colors.transparent,
    // Lift the whole sheet above the keyboard, so the message being
    // typed (and the latest answer) stays visible.
    builder: (context) => AnimatedPadding(
      duration: const Duration(milliseconds: 150),
      curve: Curves.easeOut,
      padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
      child: DraggableScrollableSheet(
        initialChildSize: 0.85,
        minChildSize: 0.5,
        maxChildSize: 0.95,
        expand: false,
        builder: (context, scrollController) =>
            _ChatSheetBody(scrollController: scrollController, caseId: caseId),
      ),
    ),
  );
}

class _ChatSheetBody extends StatefulWidget {
  const _ChatSheetBody({required this.scrollController, this.caseId});

  final ScrollController scrollController;
  final String? caseId;

  @override
  State<_ChatSheetBody> createState() => _ChatSheetBodyState();
}

class _ChatSheetBodyState extends State<_ChatSheetBody> {
  final _chatService = ChatService();
  final _inputController = TextEditingController();
  final _messages = <ChatMessage>[];

  bool _isSending = false;
  String? _errorText;

  /// The case the questions are about. Fixed for the Family Portal; chosen
  /// from [_cases] for Advocate/NGO. Null = a general question.
  String? _caseId;
  List<Case>? _cases;

  bool get _canPickCase => widget.caseId == null;

  @override
  void initState() {
    super.initState();
    _caseId = widget.caseId;
    if (_canPickCase) _loadCases();
  }

  @override
  void dispose() {
    _inputController.dispose();
    super.dispose();
  }

  Future<void> _loadCases() async {
    try {
      // GET /cases already scopes to "cases I'm a member of" for any role.
      // A plain REST call: CaseDataService's streams only fetch after a
      // WebSocket connects, which this one-shot list doesn't need.
      final response = await ApiClient.instance
          .get('/cases')
          .timeout(const Duration(seconds: 15));
      if (response.statusCode != 200) throw Exception('cases ${response.statusCode}');
      final cases = (jsonDecode(response.body) as List<dynamic>)
          .map((e) => Case.fromApi(e as Map<String, dynamic>))
          .toList();
      if (!mounted) return;
      setState(() => _cases = cases);
    } catch (_) {
      if (!mounted) return;
      setState(() => _cases = const []);
    }
  }

  String _caseLabel(Case c) {
    final name = c.undertrialName.isEmpty ? tr('Unnamed case') : c.undertrialName;
    return c.firNumber.isEmpty ? name : '$name · FIR ${c.firNumber}';
  }

  void _addNote(String text) {
    _messages.add(
      ChatMessage(
        id: 'local-${DateTime.now().microsecondsSinceEpoch}',
        role: ChatRole.note,
        text: text,
      ),
    );
  }

  void _onCaseChanged(String? caseId) {
    if (caseId == _caseId) return;
    final label = caseId == null
        ? tr('General question — no case documents will be used.')
        : tr('Now asking about {case}.', {'case': _caseLabel(_cases!.firstWhere((c) => c.id == caseId))});
    setState(() {
      _caseId = caseId;
      _errorText = null;
      _addNote(label);
    });
    _scrollToBottom();
  }

  /// The paperclip: add a PDF to the case being discussed, using the same
  /// signed-upload + OCR + facts-to-check flow as the case screens, then
  /// tell the user in the chat whether the AI can use it.
  Future<void> _pickAttachment() async {
    final caseId = _caseId;
    if (caseId == null) {
      setState(() {
        _errorText = tr('Choose a case above first, then attach a document to it.');
      });
      return;
    }
    final result = await openUploadDocumentSheet(context, caseId: caseId);
    if (result == null || !mounted) return;

    final readable =
        result.ocrStatus == 'extracted' || result.ocrStatus == 'ocr_extracted';
    final text = readable
        ? tr('Document added to this case. You can now ask about it.') +
            (result.fieldsNeedingReview > 0
                ? ' ${tr('{count} date(s)/section(s) from the scan still need checking before the AI will use them.', {'count': result.fieldsNeedingReview})}'
                : '')
        : tr("Document uploaded, but the AI can't read it yet, so it won't use it for answers.");
    setState(() {
      _errorText = null;
      _addNote(text);
    });
    _scrollToBottom();
  }

  void _ask(String question) {
    _inputController.text = question;
    _send();
  }

  Future<void> _send() async {
    final text = _inputController.text.trim();
    if (text.isEmpty || _isSending) return;

    setState(() {
      _messages.add(
        ChatMessage(
          id: 'local-${DateTime.now().microsecondsSinceEpoch}',
          role: ChatRole.user,
          text: text,
        ),
      );
      _inputController.clear();
      _isSending = true;
      _errorText = null;
    });
    _scrollToBottom();

    try {
      final reply = await _chatService.sendMessage(
        text,
        caseId: _caseId,
        language: AppLanguage.instance.value,
      );
      if (!mounted) return;
      setState(() {
        _messages.add(
          ChatMessage(
            id: 'local-${DateTime.now().microsecondsSinceEpoch}',
            role: ChatRole.assistant,
            text: reply.text,
            language: reply.language,
            textEnglish: reply.textEnglish,
            translationFailed: reply.translationFailed,
            citedDocuments: reply.citedDocuments,
            skippedDocuments: reply.skippedDocuments,
            fieldsPendingReview: reply.fieldsPendingReview,
            verificationStatus: reply.verified
                ? VerificationStatus.verified
                : VerificationStatus.unverified,
            citedSections: reply.citedSections,
            legalSources: reply.legalSources,
          ),
        );
        _isSending = false;
      });
    } on ChatUnavailableException catch (e) {
      if (!mounted) return;
      setState(() {
        _isSending = false;
        _errorText = e.toString();
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _isSending = false;
        _errorText = tr("Couldn't reach the assistant. Please try again.");
      });
    }
    _scrollToBottom();
  }

  void _scrollToBottom() {
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!widget.scrollController.hasClients) return;
      widget.scrollController.animateTo(
        widget.scrollController.position.maxScrollExtent,
        duration: const Duration(milliseconds: 200),
        curve: Curves.easeOut,
      );
    });
  }

  @override
  Widget build(BuildContext context) {
    return Container(
      decoration: const BoxDecoration(
        color: AppColors.background,
        borderRadius: BorderRadius.vertical(top: Radius.circular(20)),
      ),
      child: Column(
        children: [
          _Header(onClose: () => Navigator.of(context).pop()),
          if (_canPickCase)
            _CasePicker(
              cases: _cases,
              selectedCaseId: _caseId,
              labelFor: _caseLabel,
              onChanged: _isSending ? null : _onCaseChanged,
            ),
          const Divider(height: 1),
          Expanded(
            child: ListView(
              controller: widget.scrollController,
              padding: const EdgeInsets.all(16),
              children: [
                const _AssistantGreeting(),
                if (!_messages.any((m) => m.role != ChatRole.note) && !_isSending)
                  _SuggestedQuestions(hasCase: _caseId != null, onAsk: _ask),
                for (final message in _messages)
                  _MessageBubble(message: message),
                if (_isSending) _PendingBubble(hasCase: _caseId != null),
                if (_errorText != null) _ErrorBubble(text: _errorText!),
              ],
            ),
          ),
          Padding(
            padding: const EdgeInsets.all(16),
            child: Row(
              children: [
                IconButton(
                  icon: const Icon(
                    Icons.attach_file,
                    color: AppColors.inkMuted,
                  ),
                  tooltip: tr('Add a document to this case'),
                  onPressed: _isSending ? null : _pickAttachment,
                ),
                Expanded(
                  child: TextField(
                    controller: _inputController,
                    style: AppTextStyles.body,
                    decoration: InputDecoration(
                      hintText: tr('Ask in plain language…'),
                    ),
                    onSubmitted: (_) => _send(),
                  ),
                ),
                const SizedBox(width: 8),
                IconButton.filled(
                  style: IconButton.styleFrom(backgroundColor: AppColors.ink),
                  icon: const Icon(
                    Icons.send,
                    color: AppColors.surface,
                    size: 18,
                  ),
                  onPressed: _isSending ? null : _send,
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _Header extends StatelessWidget {
  const _Header({required this.onClose});

  final VoidCallback onClose;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 16, 8, 12),
      child: Row(
        children: [
          const Icon(Icons.balance, color: AppColors.ink, size: 20),
          const SizedBox(width: 8),
          Expanded(
            child: Text(tr('AI Legal Assistant'), style: AppTextStyles.portalTitle),
          ),
          const LanguageButton(),
          IconButton(
            icon: const Icon(Icons.close, color: AppColors.inkMuted),
            onPressed: onClose,
          ),
        ],
      ),
    );
  }
}

/// "Ask about: [case ▼]" — Advocate/NGO only. Defaults to a general
/// question so an answer is never silently grounded in the wrong case.
class _CasePicker extends StatelessWidget {
  const _CasePicker({
    required this.cases,
    required this.selectedCaseId,
    required this.labelFor,
    required this.onChanged,
  });

  final List<Case>? cases;
  final String? selectedCaseId;
  final String Function(Case) labelFor;
  final ValueChanged<String?>? onChanged;

  @override
  Widget build(BuildContext context) {
    final loaded = cases;
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 0, 16, 8),
      child: Row(
        children: [
          Text(tr('Ask about:'), style: AppTextStyles.cardSubtitle),
          const SizedBox(width: 10),
          Expanded(
            child: loaded == null
                ? const Align(
                    alignment: Alignment.centerLeft,
                    child: SizedBox(
                      height: 14,
                      width: 14,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    ),
                  )
                : DropdownButton<String?>(
                    isExpanded: true,
                    value: selectedCaseId,
                    underline: const SizedBox.shrink(),
                    style: AppTextStyles.body,
                    items: [
                      DropdownMenuItem<String?>(
                        value: null,
                        child: Text(tr('General question (no case)')),
                      ),
                      for (final c in loaded)
                        DropdownMenuItem<String?>(
                          value: c.id,
                          child: Text(
                            labelFor(c),
                            overflow: TextOverflow.ellipsis,
                          ),
                        ),
                    ],
                    onChanged: onChanged,
                  ),
          ),
        ],
      ),
    );
  }
}

class _AssistantGreeting extends StatelessWidget {
  const _AssistantGreeting();

  @override
  Widget build(BuildContext context) {
    // Static UI copy, not a ChatMessage: it's not a claim from the
    // backend, so it gets no VerificationTag — attaching one would
    // wrongly imply this canned greeting needs verification.
    return Align(
      alignment: Alignment.centerLeft,
      child: _Bubble(
        text: tr('Namaste! I am NyayMitra AI. You can ask questions or upload a legal document for me to analyze.'),
        isUser: false,
      ),
    );
  }
}

class _MessageBubble extends StatefulWidget {
  const _MessageBubble({required this.message});

  final ChatMessage message;

  @override
  State<_MessageBubble> createState() => _MessageBubbleState();
}

class _MessageBubbleState extends State<_MessageBubble> {
  /// Showing the model's own English answer instead of its translation.
  bool _showEnglish = false;

  @override
  Widget build(BuildContext context) {
    final message = widget.message;
    if (message.role == ChatRole.note) {
      // An app message, not a model claim: no bubble, no verification tag.
      return Padding(
        padding: const EdgeInsets.only(top: 12),
        child: Center(
          child: Text(
            message.text,
            textAlign: TextAlign.center,
            style: AppTextStyles.cardSubtitle,
          ),
        ),
      );
    }
    final isUser = message.role == ChatRole.user;
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Column(
        crossAxisAlignment: isUser
            ? CrossAxisAlignment.end
            : CrossAxisAlignment.start,
        children: [
          Align(
            alignment: isUser ? Alignment.centerRight : Alignment.centerLeft,
            child: _Bubble(
              text: _showEnglish && message.textEnglish != null
                  ? message.textEnglish!
                  : message.text,
              isUser: isUser,
            ),
          ),
          if (!isUser && message.textEnglish != null)
            TextButton(
              style: TextButton.styleFrom(
                padding: EdgeInsets.zero,
                minimumSize: const Size(0, 32),
                tapTargetSize: MaterialTapTargetSize.shrinkWrap,
              ),
              onPressed: () => setState(() => _showEnglish = !_showEnglish),
              child: Text(
                _showEnglish
                    ? tr('Show translation')
                    : tr('Translated by Bhashini · Show English'),
                style: AppTextStyles.cardSubtitle,
              ),
            ),
          if (!isUser && message.translationFailed)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Text(
                tr("Couldn't translate this answer right now, so it is in English."),
                style: AppTextStyles.cardSubtitle,
              ),
            ),
          if (!isUser && message.legalSources.isNotEmpty) ...[
            const SizedBox(height: 8),
            Text(tr('Based on these checked sources:'), style: AppTextStyles.cardSubtitle),
            for (final source in message.legalSources) _LegalSourceCard(source: source),
          ],
          if (!isUser) ...[
            const SizedBox(height: 6),
            VerificationTag(
              verified:
                  message.verificationStatus == VerificationStatus.verified,
              citedSections: message.citedSections,
            ),
            if (message.citedDocuments.isNotEmpty) ...[
              const SizedBox(height: 4),
              Text(
                tr('Referenced: {documents}', {'documents': message.citedDocuments.map((d) => docTypeFromApiValue(d.docType).label + (d.isScanned ? ' ${tr('(scanned)')}' : '')).join(', ')}),
                style: AppTextStyles.cardSubtitle,
              ),
              if (message.citedDocuments.any((d) => d.isScanned))
                Text(
                  tr('Scanned text can contain misread numbers or dates — check the original.'),
                  style: AppTextStyles.cardSubtitle,
                ),
            ],
            if (message.skippedDocuments.isNotEmpty) ...[
              const SizedBox(height: 4),
              Text(
                tr('Not used (scan too unclear to read reliably): {documents}. Ask your lawyer, or upload a clearer scan.', {'documents': message.skippedDocuments.map((d) => docTypeFromApiValue(d.docType).label).join(', ')}),
                style: AppTextStyles.cardSubtitle,
              ),
            ],
            if (message.fieldsPendingReview > 0) ...[
              const SizedBox(height: 4),
              Text(
                tr('{count} date(s)/section(s) from scanned documents are not confirmed yet, so the AI could not use them. They can be checked under the document\'s "facts to check".', {'count': message.fieldsPendingReview}),
                style: AppTextStyles.cardSubtitle,
              ),
            ],
          ],
        ],
      ),
    );
  }
}

class _PendingBubble extends StatelessWidget {
  const _PendingBubble({required this.hasCase});

  /// With no case there is no document to read: say "Thinking…".
  final bool hasCase;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Align(
        alignment: Alignment.centerLeft,
        child: _Bubble(
          isUser: false,
          child: Row(
            mainAxisSize: MainAxisSize.min,
            children: [
              const SizedBox(
                height: 16,
                width: 16,
                child: CircularProgressIndicator(
                  strokeWidth: 2,
                  color: AppColors.inkMuted,
                ),
              ),
              const SizedBox(width: 10),
              // A single fixed label, not staged text — there's no
              // signal from the backend distinguishing "reading your
              // document" from "the model is still generating," and
              // guessing which phase is active would just be wrong some
              // of the time for no real benefit.
              Text(hasCase ? tr('Reading your document…') : tr('Thinking…'), style: AppTextStyles.body),
            ],
          ),
        ),
      ),
    );
  }
}

class _ErrorBubble extends StatelessWidget {
  const _ErrorBubble({required this.text});

  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Align(
        alignment: Alignment.centerLeft,
        child: Container(
          padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
          decoration: BoxDecoration(
            color: AppColors.dangerBg,
            borderRadius: BorderRadius.circular(14),
          ),
          child: Text(
            text,
            style: AppTextStyles.body.copyWith(color: AppColors.danger),
          ),
        ),
      ),
    );
  }
}

class _Bubble extends StatelessWidget {
  const _Bubble({required this.isUser, this.text, this.child})
    : assert(text != null || child != null);

  final bool isUser;
  final String? text;
  final Widget? child;

  @override
  Widget build(BuildContext context) {
    return ConstrainedBox(
      constraints: BoxConstraints(
        maxWidth: MediaQuery.of(context).size.width * 0.75,
      ),
      child: Container(
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: isUser ? AppColors.ink : AppColors.border,
          borderRadius: BorderRadius.circular(14),
        ),
        child:
            child ??
            Text(
              text!,
              style: AppTextStyles.body.copyWith(
                color: isUser ? AppColors.surface : AppColors.ink,
              ),
            ),
      ),
    );
  }
}


/// Tap-to-ask questions shown before the first message, so a family that
/// does not know what to ask sees what the assistant can answer —
/// including past Supreme Court cases and the Constitution, which need no
/// uploaded file.
class _SuggestedQuestions extends StatelessWidget {
  const _SuggestedQuestions({required this.hasCase, required this.onAsk});

  final bool hasCase;
  final ValueChanged<String> onAsk;

  static const _general = [
    'What has the Supreme Court said about bail?',
    'Can police arrest someone without a reason?',
    'What does the Constitution say about arrest?',
    'What is default bail?',
    'How can we get a free lawyer?',
    'How long can an undertrial be kept in jail?',
  ];

  static const _aboutCase = [
    'When is the next hearing?',
    'What are the charges in the FIR?',
    'Are there past cases like this one?',
    'How long can a case like this take?',
    'What punishment is possible for this charge?',
  ];

  @override
  Widget build(BuildContext context) {
    final questions = [if (hasCase) ..._aboutCase, ..._general];
    return Padding(
      padding: const EdgeInsets.only(top: 14),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Text(tr('Try asking:'), style: AppTextStyles.cardSubtitle),
          const SizedBox(height: 8),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              for (final q in questions)
                ActionChip(
                  label: Text(tr(q), style: AppTextStyles.body.copyWith(fontSize: 14)),
                  backgroundColor: AppColors.surface,
                  side: const BorderSide(color: AppColors.border),
                  onPressed: () => onAsk(tr(q)),
                ),
            ],
          ),
        ],
      ),
    );
  }
}

/// One judgment / Article under an answer: name and citation; tap to read
/// the checked summary and open the full text.
class _LegalSourceCard extends StatefulWidget {
  const _LegalSourceCard({required this.source});

  final LegalSource source;

  @override
  State<_LegalSourceCard> createState() => _LegalSourceCardState();
}

class _LegalSourceCardState extends State<_LegalSourceCard> {
  bool _open = false;

  Future<void> _openFullText() async {
    final opened = await openDocumentUrl(widget.source.url);
    if (!opened && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(tr('Could not open the link.'))),
      );
    }
  }

  @override
  Widget build(BuildContext context) {
    final source = widget.source;
    return Container(
      margin: const EdgeInsets.only(top: 6),
      constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.85),
      decoration: BoxDecoration(
        color: AppColors.surface,
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: AppColors.border),
      ),
      child: InkWell(
        borderRadius: BorderRadius.circular(12),
        onTap: () => setState(() => _open = !_open),
        child: Padding(
          padding: const EdgeInsets.fromLTRB(12, 10, 12, 10),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Row(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Icon(
                    source.isJudgment ? Icons.gavel_outlined : Icons.menu_book_outlined,
                    size: 18,
                    color: AppColors.inkMuted,
                  ),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(source.title, style: AppTextStyles.body.copyWith(fontWeight: FontWeight.w600)),
                        Text(
                          source.citation ?? tr('Constitution of India'),
                          style: AppTextStyles.cardSubtitle,
                        ),
                      ],
                    ),
                  ),
                  Icon(_open ? Icons.expand_less : Icons.expand_more, size: 20, color: AppColors.inkMuted),
                ],
              ),
              if (_open) ...[
                const SizedBox(height: 8),
                Text(source.summary, style: AppTextStyles.body.copyWith(fontSize: 14)),
                const SizedBox(height: 4),
                TextButton.icon(
                  style: TextButton.styleFrom(
                    padding: EdgeInsets.zero,
                    minimumSize: const Size(0, 32),
                    tapTargetSize: MaterialTapTargetSize.shrinkWrap,
                  ),
                  onPressed: _openFullText,
                  icon: const Icon(Icons.open_in_new, size: 16),
                  label: Text(source.isJudgment ? tr('Read the full judgment') : tr('Read the full text')),
                ),
              ],
            ],
          ),
        ),
      ),
    );
  }
}
