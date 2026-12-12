import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:file_picker/file_picker.dart';
import 'package:http/http.dart' as http;

import 'api_client.dart';

class DocumentUploadOutcome {
  const DocumentUploadOutcome({
    required this.ocrStatus,
    required this.hasText,
    this.fieldsNeedingReview = 0,
  });

  final String ocrStatus;
  final bool hasText;

  final int fieldsNeedingReview;
}

class DocumentUploadException implements Exception {
  DocumentUploadException(this.message);

  final String message;

  @override
  String toString() => message;
}

const int cloudinaryUploadAttempts = 3;
Duration cloudinaryRetryDelay = const Duration(seconds: 2);

class DocumentUploadService {
  final _apiClient = ApiClient.instance;

  Future<DocumentUploadOutcome> upload({
    required String caseId,
    required String docTypeApiValue,
    required PlatformFile file,
  }) async {
    final signResponse = await _apiClient.post(
      '/documents/sign-upload',
      body: {'caseId': caseId, 'docType': docTypeApiValue},
    );
    if (signResponse.statusCode != 200) {
      throw DocumentUploadException(_readableError(signResponse));
    }
    final signed = jsonDecode(signResponse.body) as Map<String, dynamic>;

    final actualPublicId = await _uploadToCloudinary(
      signed: signed,
      file: file,
    );

    final confirmResponse = await _apiClient.post(
      '/documents/confirm-upload',
      body: {
        'caseId': caseId,
        'docId': signed['docId'],
        'docType': docTypeApiValue,
        'publicId': actualPublicId,
      },
    );
    if (confirmResponse.statusCode != 200) {
      throw DocumentUploadException(_readableError(confirmResponse));
    }
    final confirmed = jsonDecode(confirmResponse.body) as Map<String, dynamic>;
    return DocumentUploadOutcome(
      ocrStatus: confirmed['ocrStatus'] as String? ?? 'failed',
      hasText: confirmed['hasText'] as bool? ?? false,
      fieldsNeedingReview: confirmed['fieldsNeedingReview'] as int? ?? 0,
    );
  }

  Future<String> _uploadToCloudinary({
    required Map<String, dynamic> signed,
    required PlatformFile file,
  }) async {
    final Uint8List bytes;
    try {
      bytes = await file.readAsBytes();
    } catch (e) {
      throw DocumentUploadException('Selected file could not be read: $e');
    }
    return uploadToCloudinary(signed: signed, bytes: bytes, fileName: file.name);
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


Future<String> uploadToCloudinary({
  required Map<String, dynamic> signed,
  required Uint8List bytes,
  required String fileName,
}) async {
  final cloudName = signed['cloudName'] as String;
  final resourceType = signed['resourceType'] as String;
  final uploadUri = Uri.parse(
    'https://api.cloudinary.com/v1_1/$cloudName/$resourceType/upload',
  );

  http.Response? response;
  for (var attempt = 1; attempt <= cloudinaryUploadAttempts; attempt++) {
    final request = http.MultipartRequest('POST', uploadUri)
      ..fields['api_key'] = signed['apiKey'] as String
      ..fields['timestamp'] = '${signed['timestamp']}'
      ..fields['signature'] = signed['signature'] as String
      ..fields['public_id'] = signed['publicId'] as String
      ..fields['type'] = signed['type'] as String
      ..files.add(
        http.MultipartFile.fromBytes('file', bytes, filename: fileName),
      );
    try {
      final streamed = await request.send().timeout(
            const Duration(seconds: 90),
          );
      response = await http.Response.fromStream(streamed);
      if (response.statusCode < 500) break;
    } on Exception {
      response = null;
    }
    if (attempt < cloudinaryUploadAttempts) {
      await Future<void>.delayed(cloudinaryRetryDelay * attempt);
    }
  }

  if (response == null) {
    throw DocumentUploadException(
      'Could not reach the upload service. Check your internet and try again.',
    );
  }
  if (response.statusCode >= 500) {
    throw DocumentUploadException(
      'The upload service is busy (error ${response.statusCode}). '
      'Please try again in a minute.',
    );
  }
  if (response.statusCode != 200) {
    throw DocumentUploadException(_cloudinaryError(response));
  }

  final json = jsonDecode(response.body) as Map<String, dynamic>;
  return json['public_id'] as String;
}

String _cloudinaryError(http.Response response) {
  try {
    final json = jsonDecode(response.body) as Map<String, dynamic>;
    final message = (json['error'] as Map<String, dynamic>?)?['message'];
    if (message != null) return 'Upload failed: $message';
  } catch (_) {}
  return 'Upload failed (error ${response.statusCode}).';
}
