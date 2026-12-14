export const MAX_LENGTH = 1000;

export function validateMessage(value) {
  const text = value.replace(/\r\n?/g, '\n');
  if (!text.trim()) throw new Error('Write a message first.');
  if (text.length > MAX_LENGTH) throw new Error('Keep your message to 1,000 characters.');
  if (!/^[\x20-\x7e\n]+$/.test(text)) throw new Error('Use English letters, numbers, punctuation and line breaks. Emoji are not supported yet.');
  return text;
}
