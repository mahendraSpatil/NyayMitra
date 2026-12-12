import 'dart:convert';
import 'dart:typed_data';

import 'package:client/core/services/document_upload_service.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

const _signed = {
  'cloudName': 'demo',
  'resourceType': 'raw',
  'apiKey': 'key',
  'timestamp': 1,
  'signature': 'sig',
  'publicId': 'case/doc',
  'type': 'authenticated',
};

final _bytes = Uint8List.fromList([1, 2, 3]);

void main() {
  setUp(() => cloudinaryRetryDelay = Duration.zero);

  test('a 502 from Cloudinary is retried and the upload then succeeds', () async {
    var calls = 0;
    final client = MockClient((request) async {
      calls++;
      if (calls < 3) return http.Response('bad gateway', 502);
      return http.Response(jsonEncode({'public_id': 'case/doc.pdf'}), 200);
    });
    final id = await http.runWithClient(
      () => uploadToCloudinary(signed: _signed, bytes: _bytes, fileName: 'order.pdf'),
      () => client,
    );
    expect(id, 'case/doc.pdf');
    expect(calls, 3);
  });

  test('after three 502s the family sees a short message, not the response body', () async {
    var calls = 0;
    final client = MockClient((request) async {
      calls++;
      return http.Response('<html>bad gateway</html>', 502);
    });
    await expectLater(
      http.runWithClient(
        () => uploadToCloudinary(signed: _signed, bytes: _bytes, fileName: 'order.pdf'),
        () => client,
      ),
      throwsA(
        isA<DocumentUploadException>().having(
          (e) => e.message,
          'message',
          allOf(contains('busy'), contains('502'), isNot(contains('<html>'))),
        ),
      ),
    );
    expect(calls, 3);
  });

  test('a rejected upload (4xx) is not retried', () async {
    var calls = 0;
    final client = MockClient((request) async {
      calls++;
      return http.Response(jsonEncode({'error': {'message': 'Invalid Signature'}}), 401);
    });
    await expectLater(
      http.runWithClient(
        () => uploadToCloudinary(signed: _signed, bytes: _bytes, fileName: 'order.pdf'),
        () => client,
      ),
      throwsA(
        isA<DocumentUploadException>().having(
          (e) => e.message,
          'message',
          contains('Invalid Signature'),
        ),
      ),
    );
    expect(calls, 1);
  });

  test('a network error is retried, then reported plainly', () async {
    var calls = 0;
    final client = MockClient((request) async {
      calls++;
      throw http.ClientException('connection reset');
    });
    await expectLater(
      http.runWithClient(
        () => uploadToCloudinary(signed: _signed, bytes: _bytes, fileName: 'order.pdf'),
        () => client,
      ),
      throwsA(
        isA<DocumentUploadException>().having(
          (e) => e.message,
          'message',
          contains('internet'),
        ),
      ),
    );
    expect(calls, 3);
  });
}
