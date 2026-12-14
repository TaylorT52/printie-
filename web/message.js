export const MAX_LENGTH = 1000;

// Phone keyboards insert smart punctuation automatically; the printer only
// handles plain ASCII, so convert the common cases instead of rejecting them.
const REPLACEMENTS = [
  [/[‘’‚‛′ʼ]/g, "'"],
  [/[“”„‟″]/g, '"'],
  [/[‐-―−]/g, '-'],
  [/…/g, '...'],
  [/[  -   　]/g, ' '],
  [/[​-‍⁠﻿︎️]/g, ''],
  [/\t/g, '    '],
];

export function toPrintable(value) {
  let text = value.replace(/\r\n?/g, '\n');
  for (const [pattern, replacement] of REPLACEMENTS) text = text.replace(pattern, replacement);
  // é → e, ñ → n, ﬁ → fi
  return text.normalize('NFKD').replace(/[̀-ͯ]/g, '');
}

export function validateMessage(value) {
  const text = toPrintable(value);
  if (!text.trim()) throw new Error('Write a message first.');
  if (text.length > MAX_LENGTH) throw new Error('Keep your message to 1,000 characters.');
  const unsupported = [...new Set(text.match(/[^\x20-\x7e\n]/gu) || [])];
  if (unsupported.length) {
    throw new Error(`The printer can’t print ${unsupported.join(' ')} — remove ${unsupported.length === 1 ? 'it' : 'them'} and send again.`);
  }
  return text;
}
