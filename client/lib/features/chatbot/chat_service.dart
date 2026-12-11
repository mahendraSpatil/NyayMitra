import 'dart:async';
import 'dart:convert';

import '../../core/models/chat_message.dart' show CitedDocument, LegalSource, SkippedDocument;
import '../../core/services/api_client.dart';
import '../../core/localization/app_language.dart';

/// One assistant reply from POST /chat, or the outcome of a failed call.
class ChatReply {
  const ChatReply({
    required this.text,
    required this.verified,
    this.citedSections = const [],
    this.citedDocuments = const [],
    this.skippedDocuments = const [],
    this.fieldsPendingReview = 0,
    this.language = 'en',
    this.textEnglish,
    this.translationFailed = false,
    this.legalSources = const [],
  });

  final String text;

  /// Supreme Court judgments / Articles of the Constitution the answer names.
  final List<LegalSource> legalSources;

  /// The language [text] is in ('en', 'hi' or 'mr').
  final String language;

  /// The model's English answer, when [text] is its translation.
  final String? textEnglish;

  /// A Hindi/Marathi answer was asked for but could not be translated.
  final bool translationFailed;
  final bool verified;
  final List<String> citedSections;
  final List<CitedDocument> citedDocuments;
  final List<SkippedDocument> skippedDocuments;

  /// Facts from scanned documents still waiting for confirmation — the
  /// model was not shown their values.
  final int fieldsPendingReview;
}

class ChatService {
  final _apiClient = ApiClient.instance;

  // Above the backend's own LLM_TIMEOUT_S (120s on a laptop, 240s on the
  // 2-vCPU cloud VM: deploy/docker-compose.prod.yml) — this must never
  // fire first and hide a real 503/response the server was about to send.
  static const _requestTimeout = Duration(seconds: 300);

  /// [caseId] is optional: the chatbot FAB is still portal-home-level for
  /// Advocate/NGO (no single "current case" there), so only callers that
  /// do have one unambiguous case in scope (Family Portal) pass it.
  ///
  /// [language] is the app's language; for 'hi'/'mr' the server
  /// translates the model's English answer with Bhashini.
  Future<ChatReply> sendMessage(
    String message, {
    String? caseId,
    String language = 'en',
  }) async {
    final response = await _apiClient
        .post(
          '/chat',
          body: {'message': message, 'caseId': ?caseId, 'language': language},
        )
        .timeout(
          _requestTimeout,
          onTimeout: () => throw ChatHttpException(
            tr('Chat request took too long and was cancelled.'),
          ),
        );

    if (response.statusCode == 503) {
      // Distinct from the generic case below so the UI can show the
      // specific "offline/starting up" message instead of a raw HTTP
      // error — this is the backend's honest signal that the local
      // model is unreachable, never a fallback to a different one
      // (backend/app/routers/v2/chat.py).
      throw ChatUnavailableException();
    }
    if (response.statusCode == 524 || response.statusCode == 504) {
      // The tunnel / proxy gave up waiting (Cloudflare stops at ~100 s)
      // while the model was still writing — not a crash.
      throw ChatHttpException(
        tr('The AI took too long to answer this time. Try a shorter question.'),
      );
    }
    if (response.statusCode != 200) {
      throw ChatHttpException(
        'Chat request failed (${response.statusCode}): ${response.body}',
      );
    }

    final json = jsonDecode(response.body) as Map<String, dynamic>;
    return ChatReply(
      text: json['text'] as String? ?? '',
      verified: json['verificationStatus'] == 'verified',
      citedSections: (json['citedSections'] as List<dynamic>? ?? const [])
          .map((e) => e.toString())
          .toList(),
      citedDocuments: (json['citedDocuments'] as List<dynamic>? ?? const [])
          .map((e) => CitedDocument.fromMap(e as Map<String, dynamic>))
          .toList(),
      skippedDocuments:
          (json['skippedDocuments'] as List<dynamic>? ?? const [])
              .map((e) => SkippedDocument.fromMap(e as Map<String, dynamic>))
              .toList(),
      fieldsPendingReview: json['fieldsPendingReview'] as int? ?? 0,
      language: json['language'] as String? ?? 'en',
      textEnglish: json['textEnglish'] as String?,
      translationFailed: json['translationFailed'] as bool? ?? false,
      legalSources: (json['legalSources'] as List<dynamic>? ?? const [])
          .map((e) => LegalSource.fromMap(e as Map<String, dynamic>))
          .toList(),
    );
  }
}

class ChatHttpException implements Exception {
  ChatHttpException(this.message);
  final String message;

  @override
  String toString() => message;
}

/// The local model is offline/unreachable right now (a 503 from
/// /chat) — never thrown for any other status, and never followed by a
/// silent retry against a different provider.
class ChatUnavailableException implements Exception {
  @override
  String toString() =>
      tr('NyayMitra AI is starting up or offline. Please try again in a minute.');
}
