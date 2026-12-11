import 'package:flutter/material.dart';
import 'package:intl/intl.dart';

import '../models/case_document.dart';
import '../services/document_opener.dart';
import '../services/document_view_service.dart';
import '../theme/app_theme.dart';
import 'document_fields_sheet.dart';
import 'status_badge.dart';
import '../localization/app_language.dart';
import '../services/case_service.dart';

DateFormat get _dateFormat => DateFormat('MMM d, yyyy');

/// One document row — shared by the Advocate/NGO case detail screen and
/// the Family Portal's document list (the same case document, the same
/// signed-URL-per-view flow, the same extraction-status badge, so it's
/// one widget, not two copies that would drift). Tapping mints a fresh
/// signed Cloudinary URL and opens it — see document_opener.dart for why
/// opening itself is platform-conditional (url_launcher on native,
/// window.open on web).
class DocumentTile extends StatefulWidget {
  const DocumentTile({
    super.key,
    required this.caseId,
    required this.document,
    this.canDelete = false,
  });

  final String caseId;
  final CaseDocument document;

  /// Show "Delete": the uploader or a case manager (the server checks too).
  final bool canDelete;

  @override
  State<DocumentTile> createState() => _DocumentTileState();
}

class _DocumentTileState extends State<DocumentTile> {
  final _documentViewService = DocumentViewService();

  // Guards against a second tap firing a second fetch while the first is
  // still in flight — not a cache of the URL itself, which is never kept
  // around once used: every open mints a fresh one (a signed Cloudinary
  // URL is a time-limited bearer token for that file).
  bool _opening = false;

  Future<void> _open() async {
    if (_opening) return;
    setState(() => _opening = true);
    try {
      final url = await _documentViewService.fetchDownloadUrl(
        caseId: widget.caseId,
        docId: widget.document.id,
      );
      final opened = await openDocumentUrl(url);
      if (!opened) throw DocumentViewException('Could not open document.');
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(tr('Could not open document: {error}', {'error': tr('$e')})),
          action: SnackBarAction(label: tr('Retry'), onPressed: _open),
        ),
      );
    } finally {
      if (mounted) setState(() => _opening = false);
    }
  }

  bool _deleting = false;

  Future<void> _confirmAndDelete() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: Text(tr('Delete this document?'), style: AppTextStyles.cardTitle),
        content: Text(
          tr('The file and the facts read from it will be removed for everyone on this case. This cannot be undone.'),
          style: AppTextStyles.body,
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(false),
            child: Text(tr('Cancel')),
          ),
          TextButton(
            onPressed: () => Navigator.of(dialogContext).pop(true),
            child: Text(tr('Delete'), style: const TextStyle(color: AppColors.danger)),
          ),
        ],
      ),
    );
    if (confirmed != true || !mounted) return;
    setState(() => _deleting = true);
    try {
      await CaseService().deleteDocument(
        caseId: widget.caseId,
        documentId: widget.document.id,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(tr('Document deleted.'))),
      );
    } catch (e) {
      if (!mounted) return;
      setState(() => _deleting = false);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(tr('Could not delete the document: {error}', {'error': tr('$e')}))),
      );
    }
  }

  StatusTone get _extractionTone {
    switch (widget.document.ocrStatus) {
      case 'extracted':
        return StatusTone.success;
      case 'ocr_extracted':
        return StatusTone.info;
      case 'ocr_low_confidence':
        return StatusTone.danger;
      case 'no_text_layer':
        return StatusTone.warning;
      case 'failed':
        return StatusTone.danger;
      default:
        return StatusTone.info;
    }
  }

  String get _extractionLabel {
    switch (widget.document.ocrStatus) {
      case 'extracted':
        return tr('Extracted');
      // Honest wording: OCR is probabilistic, so a scan is never labelled
      // "Extracted" the way a PDF's own text layer is.
      case 'ocr_extracted':
        return tr('Scanned — text may be unreliable');
      case 'ocr_low_confidence':
        return tr('Scan unclear — not used by AI');
      case 'no_text_layer':
        return tr('No Text Layer');
      case 'failed':
        return tr('Extraction Failed');
      default:
        return tr('Processing');
    }
  }

  String _factsSummary(CaseDocument document) {
    final parts = <String>[
      if (document.fieldsNeedingReview > 0)
        tr('{count} fact(s) to check', {'count': document.fieldsNeedingReview}),
      if (document.missingFacts.isNotEmpty)
        tr('{count} not found', {'count': document.missingFacts.length}),
    ];
    if (parts.isEmpty) return tr('Key facts ({count}) →', {'count': document.fields.length});
    return '${parts.join(' · ')} →';
  }

  @override
  Widget build(BuildContext context) {
    final document = widget.document;
    final needsAttention =
        document.fieldsNeedingReview > 0 || document.missingFacts.isNotEmpty;
    return Card(
      margin: const EdgeInsets.only(bottom: 10),
      clipBehavior: Clip.antiAlias,
      child: InkWell(
        onTap: _opening ? null : _open,
        child: Padding(
          padding: EdgeInsets.fromLTRB(16, 14, widget.canDelete ? 4 : 16, 14),
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Padding(
                padding: const EdgeInsets.only(top: 2),
                child: _opening
                    ? const SizedBox(
                        width: 24,
                        height: 24,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Icon(Icons.description_outlined, color: AppColors.inkMuted),
              ),
              const SizedBox(width: 14),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    Text(document.docType.label, style: AppTextStyles.cardTitle),
                    const SizedBox(height: 2),
                    Text(
                      document.uploadedAt == null
                          ? tr('Upload pending')
                          : _dateFormat.format(document.uploadedAt!),
                      style: AppTextStyles.cardSubtitle,
                    ),
                    const SizedBox(height: 8),
                    StatusBadge(label: _extractionLabel, tone: _extractionTone),
                    if (document.fields.isNotEmpty || document.missingFacts.isNotEmpty)
                      InkWell(
                        onTap: () => openDocumentFieldsSheet(
                          context,
                          caseId: widget.caseId,
                          document: document,
                        ),
                        child: Padding(
                          padding: const EdgeInsets.symmetric(vertical: 8),
                          child: Text(
                            _factsSummary(document),
                            style: AppTextStyles.cardSubtitle.copyWith(
                              color: needsAttention ? AppColors.warning : AppColors.info,
                              fontWeight: FontWeight.w600,
                            ),
                          ),
                        ),
                      ),
                  ],
                ),
              ),
              if (widget.canDelete)
                IconButton(
                  tooltip: tr('Delete'),
                  onPressed: _deleting ? null : _confirmAndDelete,
                  color: AppColors.danger,
                  icon: _deleting
                      ? const SizedBox(
                          width: 20,
                          height: 20,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : const Icon(Icons.delete_outline),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
