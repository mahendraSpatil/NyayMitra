/// English text that reaches the screen from the server rather than from
/// the app's own code: case stages, seeded demo hearings/events/tasks,
/// labels and problems on facts read from documents, and error messages.
/// Screens pass these through tr() like any other text, so they need
/// Hindi and Marathi entries too; test/translations_test.dart checks this
/// list as well as every tr('...') in lib/. Anything else the server
/// sends (names, courts, free text someone typed) is shown as entered.
const serverTexts = <String>[
  // Case stages (stageLabel) and raw stage values.
  'Case Intake',
  'Bail Stage',
  'Document Review',
  'Drafting',
  'intake',
  'bail',
  'document_review',
  'drafting',
  // Seeded demo hearings, events and NGO tasks.
  'Arguments',
  'Bail-bond translation for the Kumar family',
  'Legal aid coordination for Amit Singh',
  'Yerwada Jail verification visit under 436A',
  // Fact labels from field extraction (backend field_label()).
  'arrest date',
  'FIR registration date',
  'hearing date',
  'offence date',
  'document date',
  'date',
  'section',
  'FIR number',
  // Fact problems that carry no quoted value.
  'This date is after the document was uploaded.',
  "Couldn't tell what this date is for.",
  "The Act (IPC/CrPC/BNS/BNSS) isn't stated next to it.",
  "The '/' in this FIR number was unclear in the scan.",
  'Arrest date is before the FIR registration date — check both.',
  'Arrest date is before the offence date — check both.',
  'Offence date is after the FIR was registered — check both.',
  'FIR registration is before the offence date — check both.',
  'FIR registration is after the arrest date — check both.',
  'Hearing date is before the arrest date — check both.',
  'Found by AI in a scan; how clearly it was read is unknown.',
  'Suggested by the AI — check it against the original.',
  // Error messages people can see.
  'Invalid email or password',
  'Enter a valid email address.',
  'Enter your full name (not an email address).',
  'Could not register with that email.',
  'That password is too common. Choose a different one.',
  'Too many registration attempts. Try again later.',
  'Signed in, but could not load your profile.',
  'Invalid invite code',
  'This invite code has already been used',
  'This invite code has expired',
  'Only a family account can redeem an invite',
  'Too many invite codes generated for this case recently. Try again later.',
  'Case not found',
  'Document not found',
  'You can only delete documents you uploaded.',
  'Only the family that created this case can delete it.',
  'Not authorized for this case',
  'Not a manager of this case',
  'Could not open document.',
  'This document has no readable text to search.',
  "This field couldn't be read — enter the correct value to confirm it.",
  'Only the advocate, NGO, or case manager can confirm document facts',
];
