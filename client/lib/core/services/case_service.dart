import 'dart:convert';

import 'package:http/http.dart' as http;

import 'api_client.dart';

class CaseServiceException implements Exception {
  CaseServiceException(this.message);

  final String message;

  @override
  String toString() => message;
}

/// Everything that mutates cases/ — creation and hearing CRUD — goes
/// through here rather than a direct write. The backend denies all
/// direct writes to the cases/case_members/hearings tables from
/// anywhere but its own routes: ownerType/createdBy/advocateUid/ngoUids/
/// familyUids are set from the caller's own verified role and uid
/// server-side, never from anything the client asserts.
class CaseService {
  final _apiClient = ApiClient.instance;

  /// Creates a case owned according to the caller's own role (advocate,
  /// ngo, or a family user with no lawyer creating their own tracker).
  /// Returns the new caseId.
  Future<String> createCase({
    required String undertrialName,
    String firNumber = '',
    String court = '',
  }) async {
    final response = await _apiClient.post(
      '/cases',
      body: {
        'undertrialName': undertrialName,
        'firNumber': firNumber,
        'court': court,
      },
    );
    if (response.statusCode != 200) {
      throw CaseServiceException(_readableError(response));
    }
    final json = jsonDecode(response.body) as Map<String, dynamic>;
    return json['caseId'] as String;
  }

  Future<void> addHearing({
    required String caseId,
    required DateTime date,
    String court = '',
    String purpose = '',
    String status = 'scheduled',
    String notes = '',
  }) async {
    final response = await _apiClient.post(
      '/cases/$caseId/hearings',
      body: {
        'date': date.toUtc().toIso8601String(),
        'court': court,
        'purpose': purpose,
        'status': status,
        'notes': notes,
      },
    );
    if (response.statusCode != 200) {
      throw CaseServiceException(_readableError(response));
    }
  }

  Future<void> updateHearing({
    required String caseId,
    required String hearingId,
    required DateTime date,
    String court = '',
    String purpose = '',
    String status = 'scheduled',
    String notes = '',
  }) async {
    final response = await _apiClient.put(
      '/cases/$caseId/hearings/$hearingId',
      body: {
        'date': date.toUtc().toIso8601String(),
        'court': court,
        'purpose': purpose,
        'status': status,
        'notes': notes,
      },
    );
    if (response.statusCode != 200) {
      throw CaseServiceException(_readableError(response));
    }
  }

  /// Logs a non-hearing Case Timeline milestone (charge sheet filed, bail
  /// application submitted, ...) — the write path case_events had none
  /// of until this. Manager-only, same as addHearing: reading the
  /// timeline is every case member's; adding to it is the manager's.
  Future<void> addCaseEvent({
    required String caseId,
    required String title,
    DateTime? date,
    String eventType = 'other',
  }) async {
    final response = await _apiClient.post(
      '/cases/$caseId/events',
      body: {
        'title': title,
        if (date != null) 'date': date.toUtc().toIso8601String(),
        'eventType': eventType,
      },
    );
    if (response.statusCode != 200) {
      throw CaseServiceException(_readableError(response));
    }
  }

  Future<void> deleteHearing({
    required String caseId,
    required String hearingId,
  }) async {
    final response = await _apiClient.delete(
      '/cases/$caseId/hearings/$hearingId',
    );
    if (response.statusCode != 200) {
      throw CaseServiceException(_readableError(response));
    }
  }

  /// DELETE /cases/{id}. Returns 'deleted' when the family's own case was
  /// deleted with everything in it, or 'left' when a family member who
  /// joined an advocate's case stopped following it.
  Future<String> removeCase(String caseId) async {
    final response = await _apiClient.delete('/cases/$caseId');
    if (response.statusCode != 200) {
      throw CaseServiceException(_readableError(response));
    }
    final json = jsonDecode(response.body) as Map<String, dynamic>;
    return json['action'] as String? ?? 'deleted';
  }

  /// DELETE /documents/{caseId}/{docId}: the document, its key facts and
  /// its stored file. Allowed for the uploader and the case's managers.
  Future<void> deleteDocument({
    required String caseId,
    required String documentId,
  }) async {
    final response = await _apiClient.delete('/documents/$caseId/$documentId');
    if (response.statusCode != 204 && response.statusCode != 200) {
      throw CaseServiceException(_readableError(response));
    }
  }

  String _readableError(http.Response response) {
    try {
      final json = jsonDecode(response.body) as Map<String, dynamic>;
      return json['detail']?.toString() ?? response.body;
    } catch (_) {
      return 'Request failed (${response.statusCode}).';
    }
  }
}
