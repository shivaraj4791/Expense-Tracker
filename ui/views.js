const pages = ['Overview','Transactions','Budgets','Insights'];
const pageSize = 12;

function header(state) {
  return `<header><div class="wrap">
    <div class="brand">
      <svg width="28" height="32" viewBox="0 0 28 32" fill="none" aria-hidden="true">
        <path d="M2 2h24v28l-6-4-6 4-6-4-6 4z" fill="currentColor"/>
        <path d="M8 9h12M8 14h12M8 19h6" stroke="var(--paper)" stroke-width="2.3"/>
      </svg>Expense Tracker
    </div>
    <nav aria-label="Main">${pages.map(page=>`<button data-action="navigate" data-id="${page}" ${state.page===page?'aria-current="page"':''}>${page}</button>`).join('')}</nav>
    <div class="tools">${button('theme',state.dark?'Light mode':'Dark mode',state.dark?'sun':'moon','plain','',true)}
      ${button('add','Add expense','plus','primary')}</div>
  </div></header>`;
}

function monthPicker(data, month) {
  const months = monthOptions(data,month);
  const index = months.indexOf(month);
  const step = (dir, label, glyph)=>`<button class="plain" data-action="month" data-id="${months[index+dir]||''}"
    aria-label="${label}" ${months[index+dir]?'':'disabled'}>${icon(glyph)}</button>`;
  return `<div class="month">
    ${step(-1,'Previous available month','left')}
    <label><span>${monthLabel(month)}</span>${icon('down',15)}<select aria-label="Month" id="month">
      ${months.map(m=>`<option value="${m}" ${m===month?'selected':''}>${monthLabel(m)}</option>`).join('')}
    </select></label>${step(1,'Next available month','right')}
  </div>`;
}

function title(data,state) {
  const overview = state.page==='Overview';
  const ledgerPage = state.page==='Transactions';
  const scope = ledgerPage?'Export results':state.page==='Insights'?'Export all':'Export month';
  const heading = overview ?
    `<h1 class="sr">Spending for ${monthLabel(state.month)}</h1>${monthPicker(data,state.month)}` :
    `<h1>${state.page}</h1>`;
  const controls = ledgerPage ? button('import','Import CSV','upload','link') :
    state.page==='Budgets' ? monthPicker(data,state.month) : '';
  return `<div class="title ${overview?'overview-title':''}">${heading}
    <div class="actions">${controls}<button class="link" data-action="export" title="${scope} as CSV" aria-label="${scope} as CSV">${icon('download')}<span>${scope}</span></button></div></div>`;
}

function transactions(data, rows, compact=false) {
  if (!rows.length) return empty('No transactions to show.');
  return `<table class="transactions ${compact?'compact':''}"><thead><tr>
    <th>Description</th><th>Date</th><th>Category</th><th>Payment</th>
    <th class="right">Amount</th><th aria-label="Actions"></th></tr></thead>
    <tbody>${rows.map(r=>`<tr data-row="${r.id}">
      <td><div class="description">${esc(r.description || r.category)}</div>
        <small>${r.description?esc(r.category)+' · ':''}${dateLabel(r.expense_date)} · ${esc(r.payment_method)}</small></td>
      <td>${dateLabel(r.expense_date)}</td><td>${esc(r.category)}</td>
      <td>${esc(r.payment_method)}</td><td class="right"><b>${money(data,r.amount)}</b></td>
      <td>${button('edit','Edit '+(r.description || r.category),'edit','plain',r.id,true)}</td></tr>`).join('')}</tbody></table>`;
}

function overview(data,state) {
  const rows = monthly(data,state.month);
  const content = rows.length ?
    `<div class="overview-grid">
      <div class="monthly">${summary(data,state.month,rows)}
      ${trend(data,state)}</div>
      <section class="recent"><div class="section-head"><h2>Recent transactions</h2>
        <button class="link" data-action="all">View ${countLabel(rows.length)} ${icon('arrow',16)}</button>
      </div>${transactions(data,rows.slice(0,6),true)}</section>
      ${breakdown(data,byCategory(rows),state.expanded)}
    </div>` :
    `<section class="blank"><h2>${data.rows.length?'No expenses in '+monthLabel(state.month):'Record your first expense'}</h2>
      <p>${data.rows.length?'Choose another month or add an expense.':'Enter an expense or import your transaction history.'}</p>
      <div class="actions">${button('add','Add expense','plus','primary')}${button('import','Import CSV','upload')}</div></section>`;
  return content+(Object.keys(data.budgets).length?budgetList(data,state,true):'');
}

function filtered(data,state) {
  const {query, category, from, to} = state.filters;
  const rows = data.rows.filter(r=>(!from || r.expense_date>=from) && (!to || r.expense_date<=to) &&
    (!category.length || category.includes(r.category)) && r.description.toLowerCase().includes(query.trim().toLowerCase()));
  switch (state.filters.order) {
    case 'Oldest first': return rows.reverse();
    case 'Highest amount': return rows.sort((a,b)=>b.amount-a.amount);
    case 'Lowest amount': return rows.sort((a,b)=>a.amount-b.amount);
    case 'Category': return rows.sort((a,b)=>a.category.localeCompare(b.category));
    default: return rows;
  }
}
function results(data,state) {
  const rows = filtered(data,state);
  const count = Math.max(1,Math.ceil(rows.length/pageSize));
  state.index = Math.min(state.index,count-1);
  const start = state.index * pageSize;
  if (state.filters.from && state.filters.to && state.filters.from>state.filters.to)
    return '<p role="alert">Choose an end date on or after the start date.</p>';
  if (!rows.length) return empty('No transactions match these filters.',button('reset','Clear filters',null,'link'));
  return `<div class="section-head"><h2 aria-live="polite">${countLabel(rows.length)}</h2>
      <b>${money(data,sum(rows))}</b></div>${transactions(data,rows.slice(start,start+pageSize))}
    ${count>1?`<div class="pagination"><button data-action="prev" aria-label="Previous page" ${state.index===0?'disabled':''}>${icon('left')}</button>
      Page ${state.index+1} of ${count}<button data-action="next" aria-label="Next page" ${state.index+1===count?'disabled':''}>${icon('right')}</button></div>`:''}`;
}
function categoryLabel(selected) {
  return selected.length===1 ? esc(selected[0]) : 'Categories ('+(selected.length||'all')+')';
}

function ledger(data,state) {
  const f = state.filters;
  if (!data.rows.length) return empty('Add your first expense or import a CSV.');
  return `<section class="filters"><label>Search description<input type="search" id="query" placeholder="Search transactions" value="${esc(f.query)}"></label>
    <label>From<input type="date" id="from" value="${esc(f.from)}"></label>
    <label>To<input type="date" id="to" value="${esc(f.to)}"></label>
    <details><summary><span>${categoryLabel(f.category)}</span> ${icon('down',15)}</summary>
      <div class="checklist">${data.categories.map(c=>`<label><input type="checkbox" name="filterCategory" value="${esc(c)}" ${f.category.includes(c)?'checked':''}>${esc(c)}</label>`).join('')}</div>
    </details>
    <label>Sort by<select id="order">${options(['Newest first','Oldest first','Highest amount','Lowest amount','Category'],f.order)}</select></label>
    ${button('reset','Reset',null,'link')}</section>
    <section id="results">${results(data,state)}</section>`;
}

function budgetList(data,state,summary=false) {
  const totals = new Map(byCategory(monthly(data,state.month)));
  const categories = data.categories.filter(c=> !summary || Object.hasOwn(data.budgets,c));
  return `<section class="section budgets"><div class="section-head"><h2>${summary?'Budget progress':'Monthly limits'}</h2>
    ${summary?button('navigate','Manage budgets',null,'link','Budgets'):'<span>Limits repeat each month</span>'}</div>
    ${categories.map(c=>{
      const spent = totals.get(c)||0, limit = Object.hasOwn(data.budgets,c) ? data.budgets[c] : 0;
      const over = limit && spent>limit;
      return `<div class="budget"><div class="description">${esc(c)}</div>
        <div>${money(data,spent)} ${limit?'of '+money(data,limit):'spent'}
        ${limit ? `<progress class="${over?'over':''}" aria-label="${esc(c)} usage" value="${Math.min(spent,limit)}" max="${limit}"></progress>`:''}</div>
        <span class="${over?'negative':''}">${limit?money(data, Math.abs(limit-spent)) + (over?' over':' left'):'No limit'}</span>
        <button class="link" data-action="budget" data-id="${esc(c)}" aria-label="${limit?'Edit':'Set'} limit for ${esc(c)}">${limit?'Edit limit':'Set limit'}</button></div>`;
    }).join('')}</section>`;
}

function insightsView(data,state) {
  const report = state.report;
  if (!report) return `<div class="blank" role="${state.reportError?'alert':'status'}">${state.reportError ?
    esc(state.reportError)+button('retry','Try again') : '<span class="spinner"></span> Analyzing spending…'}</div>`;
  const f = report.forecast;
  const history = f ? [...Object.entries(f.history).slice(-6), [f.label,f.prediction]] : [];
  const max = Math.max(1,...history.map(entry=>entry[1]));
  const outliers = new Map(data.rows.map(r=>[r.id,r]));
  return `<div class="insight-grid"><section class="panel"><h2>Spending forecast</h2>
    ${f ? `<div class="total">${money(data,f.prediction)}</div>
      <p>Estimate for ${monthLabel(f.label)} based on ${Object.keys(f.history).length} past months with expenses.</p>
      ${history.map(([key,v])=>`<div class="bar ${key===f.label?'prediction':''}">${monthLabel(key,true)} ${key.slice(0,4)}
        <i style="width:${v/max*100}%"></i><b>${money(data,v)}</b></div>`).join('')}`:
      empty('Record expenses in at least three past months for a forecast.')}</section>
    <section class="panel"><h2>Currency converter</h2>
    <form id="convert"><label>Amount<input name="amount" type="number" min="0" step="0.01" required inputmode="decimal" placeholder="0.00"></label>
      <div class="pair">${['source','target'].map((key,i)=>`<label>${i?'To':'From'}<input name="${key}" value="${i?'USD':esc(data.currency)}" required maxlength="3" pattern="[A-Za-z]{3}" title="Three-letter currency code"></label>`).join('')}</div>
      <button class="primary">Convert</button><output></output><div role="alert"></div>
    </form></section></div>
    <section class="section"><div class="section-head"><h2>Unusual expenses</h2></div>
      ${report.unusual?.length ? '<p>These amounts stand out in your transaction history. Review them for possible errors.</p>'+transactions(data,report.unusual.map(id=>outliers.get(id)).filter(Boolean)) :
        empty(report.unusual ? 'No unusual expenses found.' : 'Add at least 20 expenses to check for unusual spending.')}</section>
    ${heatmap(data,state.month)}`;
}
