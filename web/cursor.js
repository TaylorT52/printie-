// A blinking block cursor for textareas/inputs. Browsers can't reliably draw
// one natively (caret-shape is not in Safari), so mirror the text up to the
// caret in an invisible copy of the field, measure where the caret lands, and
// draw a block there. The native caret is hidden only once this is running.
const COPIED = ['fontFamily', 'fontSize', 'fontWeight', 'fontStyle', 'lineHeight', 'letterSpacing', 'tabSize', 'textIndent', 'textTransform', 'wordSpacing'];

export function blockCursor(field) {
  const wrap = document.createElement('div');
  wrap.className = 'cursor-wrap';
  field.replaceWith(wrap);
  wrap.append(field);
  const mirror = document.createElement('div');
  mirror.className = 'cursor-mirror';
  mirror.setAttribute('aria-hidden', 'true');
  const cursor = document.createElement('span');
  cursor.className = 'block-cursor';
  cursor.setAttribute('aria-hidden', 'true');
  wrap.append(mirror, cursor);
  field.classList.add('has-block-cursor');
  const multiline = field.tagName === 'TEXTAREA';
  let idle;

  function update() {
    const start = field.selectionStart;
    if (document.activeElement !== field || start !== field.selectionEnd || start == null) {
      cursor.hidden = true;
      return;
    }
    const style = getComputedStyle(field);
    for (const name of COPIED) { mirror.style[name] = style[name]; cursor.style[name] = style[name]; }
    const px = name => parseFloat(style[name]) || 0;
    mirror.style.whiteSpace = multiline ? 'pre-wrap' : 'pre';
    mirror.style.width = `${field.clientWidth + px('borderLeftWidth') + px('borderRightWidth')}px`;
    mirror.style.padding = `${px('paddingTop') + px('borderTopWidth')}px ${px('paddingRight') + px('borderRightWidth')}px 0 ${px('paddingLeft') + px('borderLeftWidth')}px`;

    const masked = field.type === 'password';
    const text = masked ? '•'.repeat(field.value.length) : field.value;
    const under = text[start] && text[start] !== '\n' ? text[start] : ' ';
    const lineHeight = px('lineHeight') || px('fontSize') * 1.2;
    const marker = document.createElement('span');
    marker.textContent = under;
    marker.style.cssText = `display:inline-block;vertical-align:top;height:${lineHeight}px`;
    mirror.replaceChildren(document.createTextNode(text.slice(0, start)), marker);

    const left = marker.offsetLeft - field.scrollLeft;
    const top = marker.offsetTop - field.scrollTop;
    const visible = top >= 0 && top + lineHeight <= field.clientHeight + px('borderTopWidth') + 1 && left >= 0 && left <= field.clientWidth;
    cursor.hidden = !visible;
    cursor.textContent = under;
    cursor.style.left = `${left}px`;
    cursor.style.top = `${top}px`;
    cursor.style.width = `${Math.max(marker.offsetWidth, 4)}px`;
    cursor.style.height = `${lineHeight}px`;
    // Solid while typing or moving; blink once idle, like a terminal.
    cursor.classList.remove('blink');
    clearTimeout(idle);
    idle = setTimeout(() => cursor.classList.add('blink'), 500);
  }

  const later = () => requestAnimationFrame(update);
  for (const type of ['input', 'focus', 'blur', 'scroll', 'keyup', 'pointerup', 'select']) field.addEventListener(type, later);
  document.addEventListener('selectionchange', later);
  window.addEventListener('resize', later);
  new ResizeObserver(later).observe(field);
  document.fonts?.ready.then(later);
  update();
  return update;
}
