function summary(data, month, rows) {
  const previous = shiftMonth(month,-1);
  const future = rows.some(r=>r.expense_date>data.today);
  const partial = !future && data.today.startsWith(month) && data.today<monthEnd(month);
  const days = partial ? Number(data.today.slice(-2)) : daysInMonth(month);
  const cutoff = partial ? Math.min(days,daysInMonth(previous)) : daysInMonth(previous);
  const prior = monthly(data,previous).filter(r=>+r.expense_date.slice(-2)<=cutoff);
  const period = partial ? (cutoff===1?'1':'1–'+cutoff)+' '+monthLabel(previous,true) : monthLabel(previous);
  const total = sum(rows), last = sum(prior);
  let comparison = 'No entries for '+period;
  if (future) comparison = 'Includes future dates';
  else if (total===last) comparison = 'Same as '+period;
  else if (last) {
    const pct = Math.abs((total/last-1)*100);
    comparison = (pct<0.1?'&lt;0.1':pct.toFixed(1))+'% '+(total>last?'more':'less')+' than '+period;
  }
  const countDelta = rows.length-prior.length;
  const countComparison = !future && prior.length ?
    `<small>${countDelta===0?'Same count as':Math.abs(countDelta)+(countDelta>0?' more than':' fewer than')} ${period}</small>` : '';
  return `<section class="summary" aria-label="Monthly summary">
    <h2>${future?'Total recorded':'Total spent'}</h2>
    <div class="total">${money(data,total)}</div>
    <p>${comparison}</p>
    <dl><div><dt>Daily average</dt><dd>${money(data,total/days)}</dd><small>Over ${days} day${days===1?'':'s'}</small></div>
    <div><dt>Transactions</dt><dd>${rows.length}</dd>${countComparison}</div></dl></section>`;
}

function trend(data, state) {
  const daily = state.range==='Daily';
  const current = data.today.startsWith(state.month);
  let n = daily ? daysInMonth(state.month) : parseInt(state.range,10);
  if (daily && current) n = Number(data.today.slice(-2));
  const totals = new Map();
  for (const row of data.rows) {
    const key = row.expense_date.slice(0,daily ? 10 : 7);
    if (daily && current && key.startsWith(state.month)) n=Math.max(n,Number(key.slice(-2)));
    totals.set(key,(totals.get(key)||0)+Math.round(row.amount*100));
  }
  const bars = Array.from({length:n}, (_,i)=>{
    const key = daily ? state.month+'-'+pad(i+1) : shiftMonth(state.month,i-n+1);
    const amount = (totals.get(key)||0)/100;
    const name = daily ? dateLabel(key) : monthLabel(key);
    const label = daily ? i+1 : monthLabel(key,true);
    return {key,amount,name,label};
  });
  const max = Math.max(...bars.map(b=>b.amount));
  const scale = 10**Math.floor(Math.log10(max/4));
  const tick = Math.max(0.01,Math.ceil(max/4/scale)*scale);
  const fmt = new Intl.NumberFormat('en-US',{notation:'compact',maximumFractionDigits:2});
  const lines = Array.from({length:5},(_,i)=>
    `<div class="rule" style="bottom:${25*i}%"><span>${esc(data.symbol)}${fmt.format(tick*i)}</span></div>`).join('');
  const plot = bars.map(({key,name,label,amount},i)=>{
    const height = amount/(4*tick)*100;
    const detail = esc(name)+' · '+(amount ? money(data,amount) : 'No entries');
    const hide = daily && i%Math.ceil(n/6)!==0;
    return `<button type="button" class="column ${i===n-1?'selected':''}" data-action="period" data-id="${key}"
      aria-label="${detail}" ${amount?'':'aria-disabled="true"'}>
      ${amount?`<i style="height:${height}%"></i>`:'<span class="missing">–</span>'}
      <span class="tick">${hide?'':label}</span>
      <span class="tip ${i<n*.32?'start':i>=n*.65?'end':''}">${detail}</span></button>`;
  }).join('');
  const note = !daily && data.today.startsWith(state.month) && data.today<monthEnd(state.month)
    ? monthLabel(state.month,true)+' is in progress' : '';
  return `<section class="history"><div class="section-head">
    <h2>Spending history</h2><select aria-label="History period" id="range">
      ${options(['6 months','12 months','Daily'],state.range)}</select></div>
    <div class="plot ${daily?'daily':n===12?'year':''}">${lines}${plot}</div>
    <p class="chart-note">${[note,bars.some(b=>!b.amount)?'– No entries':''].filter(Boolean).join(' · ')}</p>
    </section>`;
}

function breakdown(data,groups,expanded) {
  const total = groups.reduce((n,[,amount])=>n+amount,0);
  const visible = expanded ? groups : groups.slice(0,6);
  return `<section class="categories"><div class="section-head"><h2>By category</h2>
    <span>${groups.length} ${groups.length===1?'category':'categories'}</span></div>
    ${visible.map(([name,value])=>{
      const pct = value/total*100;
      return `<button class="category" data-action="category" data-id="${esc(name)}">
        <span>${esc(name)}</span><small>${pct<0.1?'&lt;0.1':pct.toFixed(1)}%</small>
        <b>${money(data,value)}</b><i><span style="width:${pct}%"></span></i>
      </button>`;
    }).join('')}
    ${groups.length>6?button('expand',expanded?'Show fewer categories':'Show '+(groups.length-6)+' more',expanded?'left':'down','link'):''}</section>`;
}

function heatmap(data, month) {
  const rows = monthly(data,month);
  const byDay = new Map();
  let max = 0;
  for (const row of rows) {
    if (!byDay.has(row.category)) byDay.set(row.category,Array(7).fill(0));
    const day = (new Date(row.expense_date+'T00:00:00').getDay()+6)%7;
    const week = byDay.get(row.category);
    week[day] += Math.round(row.amount*100);
    max = Math.max(max,week[day]/100);
  }
  const cells = byCategory(rows).map(([name])=>[name,byDay.get(name).map(cents=>cents/100)]);
  return `<section class="section" id="weekdays"><div class="section-head"><h2>Spending by weekday</h2>${monthPicker(data,month)}</div>
    ${!cells.length?empty('No entries for '+monthLabel(month)+'.'):`<div class="scroll" tabindex="0" role="region" aria-label="Weekday totals"><table class="heat"><thead><tr><th>Category</th>
      ${['Mon','Tue','Wed','Thu','Fri','Sat','Sun'].map(d=>'<th>'+d+'</th>').join('')}</tr></thead>
      <tbody>${cells.map(([cat,values])=>`<tr><th>${esc(cat)}</th>${values.map(v=>`<td style="background:rgba(32,151,119,${Math.sqrt(v/max)*.34})">${v?money(data,v):'—'}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`}
    </section>`;
}
