/// [note] is a line from the app itself (a document was added, the case
/// changed) — never a model claim, so it gets no VerificationTag.
enum ChatRole { user, assistant, note }

/// Never defaults to verified: an unrecognized or missing value must read
/// as unverified, per NyayMitra.md's fail-closed rule for anything reaching a
/// user before it has passed verification.
enum VerificationStatus { verified, unverified }

/// Which of a case's documents were in scope for a reply — not the same
/// thing as citedSections (specific statute sections, once law-grounding
/// verification exists). This is "what was in context," independent of
/// whether any claim was verified against it. Backend-added ahead of
/// document_faithfulness verification existing, since that check will
/// need to know what was in scope to check claims against.
class CitedDocument {
  const CitedDocument({
    required this.docId,
    required this.docType,
    this.textSource = 'text_layer',
    this.ocrConfidence,
  });

  final String docId;
  final String docType;

  /// 'text_layer' or 'ocr' — how the text the model saw was obtained.
  final String textSource;
  final double? ocrConfidence;

  bool get isScanned => textSource == 'ocr';

  factory CitedDocument.fromMap(Map<String, dynamic> map) {
    return CitedDocument(
      docId: map['docId'] as String? ?? '',
      docType: map['docType'] as String? ?? '',
      textSource: map['textSource'] as String? ?? 'text_layer',
      ocrConfidence: (map['ocrConfidence'] as num?)?.toDouble(),
    );
  }
}

/// A document with text that the AI did NOT use (e.g. a scan too unclear
/// to trust) — shown so an answer never silently ignores an upload.
class SkippedDocument {
  const SkippedDocument({required this.docId, required this.docType});

  final String docId;
  final String docType;

  factory SkippedDocument.fromMap(Map<String, dynamic> map) {
    return SkippedDocument(
      docId: map['docId'] as String? ?? '',
      docType: map['docType'] as String? ?? '',
    );
  }
}

/// A checked Supreme Court judgment or Article of the Constitution the
/// answer relies on (backend app/llm/precedent_kb.py).
class LegalSource {
  const LegalSource({
    required this.kind,
    required this.title,
    required this.summary,
    required this.url,
    this.citation,
  });

  /// 'judgment' or 'article'.
  final String kind;
  final String title;
  final String? citation;
  final String summary;

  /// A search for the full text on Indian Kanoon.
  final String url;

  bool get isJudgment => kind == 'judgment';

  factory LegalSource.fromMap(Map<String, dynamic> map) {
    return LegalSource(
      kind: map['kind'] as String? ?? 'judgment',
      title: map['title'] as String? ?? '',
      citation: map['citation'] as String?,
      summary: map['summary'] as String? ?? '',
      url: map['url'] as String? ?? '',
    );
  }
}

class ChatMessage {
  final String id;
  final ChatRole role;
  final String text;
  final String? language;

  /// The model's own English answer when [text] is a Bhashini translation
  /// of it — kept so the reader can compare ("Show English").
  final String? textEnglish;

  /// The reader asked for Hindi/Marathi but translation failed, so [text]
  /// is the English answer.
  final bool translationFailed;
  final VerificationStatus verificationStatus;
  final List<String> citedSections;
  final List<CitedDocument> citedDocuments;
  final List<SkippedDocument> skippedDocuments;
  final int fieldsPendingReview;
  final List<LegalSource> legalSources;

  const ChatMessage({
    required this.id,
    this.role = ChatRole.user,
    this.text = '',
    this.language,
    this.textEnglish,
    this.translationFailed = false,
    this.verificationStatus = VerificationStatus.unverified,
    this.citedSections = const [],
    this.citedDocuments = const [],
    this.skippedDocuments = const [],
    this.fieldsPendingReview = 0,
    this.legalSources = const [],
  });
}
