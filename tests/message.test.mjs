import test from 'node:test';
import assert from 'node:assert/strict';
import { validateMessage } from '../web/message.js';

test('accepts multiline ASCII and normalizes pasted line endings', () => {
  assert.equal(validateMessage('hello\r\nTaylor'), 'hello\nTaylor');
});
test('converts phone smart punctuation and accents to plain text', () => {
  assert.equal(validateMessage('it’s “fine” — really…'), 'it\'s "fine" - really...');
  assert.equal(validateMessage('café niño\ttab'), 'cafe nino    tab');
});
test('rejects blank, oversized, emoji and raw printer commands, naming bad characters', () => {
  for (const message of [' \n', 'a'.repeat(1001), '\x1b@cut', '日本']) assert.throws(() => validateMessage(message));
  assert.throws(() => validateMessage('hello 👋'), /can’t print 👋/);
});
