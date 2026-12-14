import test from 'node:test';
import assert from 'node:assert/strict';
import { validateMessage } from '../web/message.js';

test('accepts multiline ASCII and normalizes pasted line endings', () => {
  assert.equal(validateMessage('hello\r\nTaylor'), 'hello\nTaylor');
});
test('rejects blank, oversized, emoji and raw printer commands', () => {
  for (const message of [' \n', 'a'.repeat(1001), 'hello 👋', '\x1b@cut', '\ttext']) {
    assert.throws(() => validateMessage(message));
  }
});
