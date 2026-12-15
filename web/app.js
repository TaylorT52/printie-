import { createClient } from '@supabase/supabase-js';
import { validateMessage, toPrintable, MAX_LENGTH } from './message.js';
import { blockCursor } from './cursor.js';

const $ = id => document.getElementById(id);
const client = __SUPABASE_URL__ && __SUPABASE_KEY__
  ? createClient(__SUPABASE_URL__, __SUPABASE_KEY__, { auth: { persistSession: false, autoRefreshToken: false } })
  : null;
const passcodeKey = 'printie.passcode';
// Reuse a request ID after a lost response, including a page reload.
const requestKey = 'printie.pending-request';
let sending = false;

function notice(message, error = false) {
  $('notice').textContent = message;
  $('notice').classList.toggle('error', error);
  $('notice').hidden = !message;
}
function updatePreview() {
  $('preview').textContent = toPrintable($('message').value) || 'hi Taylor';
  $('counter').textContent = `${$('message').value.length.toLocaleString()} / ${MAX_LENGTH.toLocaleString()}`;
}

$('message').maxLength = MAX_LENGTH;
$('message').addEventListener('input', updatePreview);
// Enter adds a line, like a multi-line shell command; Cmd/Ctrl+Enter sends.
$('print-form').addEventListener('keydown', event => {
  if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) { event.preventDefault(); $('print-form').requestSubmit(); }
});
$('passcode').value = localStorage.getItem(passcodeKey) || '';

$('print-form').onsubmit = async event => {
  event.preventDefault();
  if (sending || !client) return;
  try {
    const typed = $('message').value;
    const message = validateMessage(typed);
    const passcode = $('passcode').value;
    if (!passcode) throw new Error('Enter the passcode.');
    let pending;
    try { pending = JSON.parse(sessionStorage.getItem(requestKey)); } catch { /* New request. */ }
    if (pending?.message !== message) pending = { message, id: crypto.randomUUID() };
    sessionStorage.setItem(requestKey, JSON.stringify(pending));
    sending = true; $('send').disabled = true; $('send').textContent = 'sending…';
    const { data, error } = await client.rpc('submit_job', { p_id: pending.id, p_message: message, p_passcode: passcode });
    if (error) throw error;
    if (!data) { $('passcode').focus(); throw new Error('That passcode didn’t work.'); }
    localStorage.setItem(passcodeKey, passcode);
    sessionStorage.removeItem(requestKey);
    if ($('message').value === typed) $('message').value = '';
    updatePreview();
    refreshCursors.forEach(refresh => refresh());
    notice('Sent! It will print as soon as the Pi picks it up (usually within a few seconds).');
  } catch (error) {
    const retry = error.name === 'Error' ? '' : ' If the connection dropped, sending the same text again won’t print it twice.';
    notice(`${error.message}${retry}`, true);
  } finally { sending = false; $('send').disabled = !client; $('send').textContent = 'send to printer ↵'; }
};

const refreshCursors = [blockCursor($('message')), blockCursor($('passcode'))];
updatePreview();
if (!client) {
  $('setup').hidden = false;
  $('send').disabled = true;
  $('send').textContent = 'not connected';
}
