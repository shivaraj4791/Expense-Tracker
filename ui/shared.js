// Shared rendering helpers. Dynamic text and attribute values must pass through esc.
const esc = value => String(value ?? '').replace(/[&<>"']/g, char => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
})[char]);

const paths = {
  plus:'M5 12h14 M12 5v14', close:'M6 6l12 12 M6 18L18 6',
  left:'M15 6l-6 6 6 6', right:'M9 6l6 6-6 6', down:'M6 9l6 6 6-6',
  arrow:'M4 12h16 M14 6l6 6-6 6',
  moon:'M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z',
  sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0 M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1.5 1.5 M17.5 17.5L19 19 M5 19l1.5-1.5 M17.5 6.5L19 5',
  download:'M12 3v12 M7 10l5 5 5-5 M4 15v4q0 2 2 2h12q2 0 2-2v-4',
  upload:'M12 15V3 M7 8l5-5 5 5 M4 15v4q0 2 2 2h12q2 0 2-2v-4',
  edit:'M14 5l5 5 M4 15L16 3q1-1 2 0l3 3q1 1 0 2L9 20l-6 1z',
  trash:'M3 6h18 M9 6V3h6v3 M5 6l1 15h12l1-15 M10 10v7 M14 10v7',
};
function icon(name, size = 18) {
  const path = Object.hasOwn(paths, name) ? paths[name] : '';
  return `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="${path}"/></svg>`;
}

function button(action, label, glyph, style = '', id = '', compact = false) {
  return `<button type="button" data-action="${action}" data-id="${esc(id)}" class="${style}"
    ${compact ? 'aria-label="'+esc(label)+'" title="'+esc(label)+'"' : ''}>
    ${glyph ? icon(glyph) : ''}${compact ? '' : esc(label)}</button>`;
}

function options(list, selected) {
  return list.map(item => `<option ${item === selected ? 'selected' : ''} value="${esc(item)}">${esc(item)}</option>`).join('');
}

const number = new Intl.NumberFormat('en-IN', {minimumFractionDigits:2, maximumFractionDigits:2});
const money = (data, value) => esc(data.symbol) + number.format(value);
const dateLabel = iso => new Date(iso+'T00:00:00').toLocaleDateString('en-GB', {day:'numeric', month:'short', year:'numeric'});
const monthLabel = (key, short = false) => new Date(key+'-01T00:00:00')
  .toLocaleDateString('en-GB', short ? {month:'short'} : {month:'long', year:'numeric'});
const pad = n => String(n).padStart(2, '0');
function shiftMonth(key, step) {
  const [year, month] = key.split('-').map(Number);
  const d = new Date(year, month - 1 + step, 1);
  return d.getFullYear() + '-' + pad(d.getMonth()+1);
}

const sum = rows => rows.reduce((cents, row) => cents + Math.round(row.amount * 100), 0) / 100;
const monthly = (data, month) => data.rows.filter(row => row.expense_date.startsWith(month));
function byCategory(rows) {
  const groups = new Map();
  for (const row of rows) {
    if (!groups.has(row.category)) groups.set(row.category, []);
    groups.get(row.category).push(row);
  }
  return Array.from(groups, ([name, items]) => [name, sum(items)]).sort((a,b) => b[1]-a[1]);
}


const daysInMonth = month => new Date(...month.split('-').map(Number),0).getDate();
const monthEnd = month => month+'-'+pad(daysInMonth(month));
const countLabel = n => n+' transaction'+(n===1?'':'s');

function empty(message, action='') {
  return `<div class="empty"><p>${esc(message)}</p>${action}</div>`;
}

function monthOptions(data, month) {
  return [...new Set([data.today.slice(0,7),month,...data.rows.map(row=>row.expense_date.slice(0,7))])].sort();
}
