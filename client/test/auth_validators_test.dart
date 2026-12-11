import 'package:client/core/localization/app_language.dart';
import 'package:client/features/auth/auth_validators.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  setUp(() => AppLanguage.instance.value = 'en');

  test('a name typed into the email box is rejected', () {
    expect(validateEmail('Ramesh Kumar'), 'Enter a valid email address.');
    expect(validateEmail('ramesh@example'), 'Enter a valid email address.');
    expect(validateEmail(' ramesh@example.com '), isNull);
  });

  test('an email typed into the name box is rejected', () {
    expect(validateFullName('ramesh@example.com'), 'Enter your full name (not an email address).');
    expect(validateFullName('12345'), 'Enter your full name (not an email address).');
    expect(validateFullName('A'), 'Enter your full name (not an email address).');
    expect(validateFullName('Ramesh Kumar'), isNull);
    expect(validateFullName('रमेश कुमार'), isNull);
  });

  test('empty fields keep their own message', () {
    expect(validateEmail(''), 'Enter your email');
    expect(validateFullName('  '), 'Enter your name');
  });
}
