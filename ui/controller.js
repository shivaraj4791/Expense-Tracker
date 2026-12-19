const defaultFilters = () => ({query:'',from:'',to:'',category:[],order:'Newest first'});

export default function mount({parentElement, data, setTriggerValue}) {
  const root = parentElement.querySelector('#tracker');
  if (!root || !data) return;
  const state = root.trackerState ??= {
    month:data.today.slice(0,7), page:'Overview', range:'6 months', expanded:false,
    dark:localStorage.getItem('expense-theme')==='dark', filters:defaultFilters(), index:0,
  };
  const find = selector=>root.querySelector(selector);
  function toast(message) {
    const box = find('#toast');
    box.textContent = message;
    clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(()=>box.textContent='',4000);
  }
  function busy(form, value, label) {
    if (!form) return;
    form.setAttribute('aria-busy',String(value));
    for (const el of form.elements) el.disabled = value;
    const submit = form.querySelector('button:not([type])');
    if (value) {
      form.querySelector('[role=alert]').textContent = '';
      submit.dataset.original = submit.textContent;
      submit.innerHTML = '<span class="spinner"></span>'+label;
    } else submit.textContent = submit.dataset.original;
  }
  function send(action, fields={}, form=null) {
    if (state.pending) return;
    const token = crypto.randomUUID().replaceAll('-','');
    state.pending = {token,action,form,fields};
    busy(form,true,({convert:'Converting…',import:'Importing…',delete:'Deleting…',suggest:'Checking…'})[action] || 'Saving…');
    state.pending.timer = setTimeout(()=>{
      if (state.pending?.token!==token) return;
      const message = ['insights','convert','suggest'].includes(action)
        ? 'The request timed out. Try again.'
        : 'Could not confirm the save. Reload and check your records before trying again.';
      receive({error:message});
    },30000);
    setTriggerValue('request',{...fields,action,token});
  }
  function render() {
    root.classList.toggle('dark',state.dark);
    const views = {Overview:overview,Transactions:ledger,Budgets:budgetList,Insights:insightsView};
    root.innerHTML = header(state)+`<main class="wrap">${title(data,state)}${views[state.page](data,state)}</main>
      <dialog aria-labelledby="dialog-title"></dialog><div id="toast" role="status"></div>`;
    find('dialog').oncancel = e=>{
      e.preventDefault();
      if (!state.pending) cancelDialog(e.currentTarget);
    };
    if (state.page==='Insights' && !state.report && !state.reportError) send('insights');
  }
  function selectPeriod(key,value) {
    state[key]=value;
    const weekdays=find('#weekdays');
    if (weekdays && key==='month') weekdays.outerHTML=heatmap(data,value);
    else render();
    find('#'+key).focus({preventScroll:true});
  }
  function navigate(page) {
    state.page = page;
    render();
    root.scrollIntoView({block:'start'});
    find('nav [aria-current]').focus({preventScroll:true});
  }
  function receive(reply) {
    const {action,form,fields} = state.pending;
    clearTimeout(state.pending.timer);
    state.pending = null;
    busy(form,false);
    if (action==='insights') {
      state.report = reply.error ? null : reply;
      state.reportError = reply.error;
      if (state.page==='Insights') render();
    } else if (reply.error) {
      const alert = form.querySelector('[role=alert]');
      alert.textContent = reply.error;
      alert.scrollIntoView({block:'nearest'});
    } else if (action==='suggest') {
      form.elements.category.value = reply.suggestion;
      form.querySelector('output').textContent = 'Suggested category: '+reply.suggestion;
    } else if (action==='convert') {
      form.querySelector('output').textContent = reply.converted;
    } else {
      find('dialog').close();
      state.report = state.reportError = null;
      if (['add','edit'].includes(action)) state.month = fields.date.slice(0,7);
      if (action==='import') {
        state.page='Transactions';
        state.filters=defaultFilters();
        state.index=0;
      }
      render();
      toast(reply.message);
      const controls = Array.from(root.querySelectorAll('button[data-action]'));
      const next = controls.find(b=>b.dataset.action===action && b.dataset.id===((action==='budget'?fields.category:fields.id)||'')) ||
        find('nav [aria-current]');
      next.focus({preventScroll:true});
    }
  }

  root.onclick = event=>{
    const target = event.target.closest('[data-action]:not(form)');
    const row = event.target.closest('[data-row]');
    const details = find('details');
    if (details && !details.contains(event.target)) details.open=false;
    if (target?.getAttribute('aria-disabled')==='true') return;
    if (state.pending && state.pending.action!=='insights') return;
    if (state.pending && !['navigate','theme','export'].includes(target?.dataset.action)) {
      toast('Finishing the spending analysis…');
      return;
    }
    if (!target) {
      if (row) openForm(root,data,'edit',row.dataset.row);
      return;
    }
    const {action,id} = target.dataset;
    switch(action) {
      case 'navigate':
        navigate(id);
        break;
      case 'month':
        selectPeriod('month',id);
        break;
      case 'category': case 'period': case 'all': {
        const period = action==='period'?id:state.month;
        const day = period.length===10;
        state.filters = {...defaultFilters(),from:day?period:period+'-01',to:day?period:monthEnd(period),
          category:action==='category'?[id]:[]};
        state.index=0;
        navigate('Transactions');
        break;
      }
      case 'reset':
        state.filters=defaultFilters();
        state.index=0;
        render();
        find('#query')?.focus();
        break;
      case 'next': case 'prev':
        state.index += action==='next'?1:-1;
        find('#results').innerHTML=results(data,state);
        find('.pagination button:not(:disabled)')?.focus({preventScroll:true});
        find('#results').scrollIntoView({block:'start'});
        break;
      case 'theme':
        state.dark=!state.dark;
        localStorage.setItem('expense-theme',state.dark?'dark':'light');
        root.classList.toggle('dark',state.dark);
        target.innerHTML=icon(state.dark?'sun':'moon');
        target.title=state.dark?'Light mode':'Dark mode';
        target.setAttribute('aria-label',target.title);
        break;
      case 'expand':
        state.expanded=!state.expanded;
        render();
        find('[data-action=expand]').focus({preventScroll:true});
        break;
      case 'export': {
        const rows = state.page==='Transactions' ? filtered(data,state) :
          state.page==='Insights' ? data.rows : monthly(data,state.month);
        if (rows.length) download(rows);
        else toast('No transactions to export.');
        break;
      }
      case 'cancel': cancelDialog(find('dialog')); break;
      case 'confirm': {
        const original = target.form.dataset.revision;
        if (data.rows.find(row=>String(row.id)===id)?.revision!==original) {
          target.form.querySelector('[role=alert]').textContent='This expense changed. Reload before deleting it.';
          break;
        }
        confirmDelete(find('dialog'),data,id);
        break;
      }
      case 'suggest': {
        const form = target.form;
        const description = form.elements.description.value.trim();
        if (description) send(action,{description},form);
        else form.querySelector('[role=alert]').textContent='Enter a description first.';
        break;
      }
      case 'retry': state.reportError=null; render(); break;
      default: openForm(root,data,action,id);
    }
  };
  root.onkeydown = event=>{
    if (event.key==='Escape' && find('details[open]')) {
      find('details').open=false;
      find('summary').focus();
    }
  };
  root.oninput = ({target})=>{
    if (target.form) {
      target.form.querySelector('[role=alert]').textContent='';
      const output = target.form.querySelector('output');
      if (output) output.textContent='';
    }
    if (!target.closest('.filters')) return;
    if (target.name==='filterCategory') {
      state.filters.category=Array.from(root.querySelectorAll('[name=filterCategory]:checked'),el=>el.value);
      find('summary span').innerHTML=categoryLabel(state.filters.category);
    } else state.filters[target.id]=target.value;
    state.index=0;
    find('#results').innerHTML=results(data,state);
  };
  root.onchange = ({target})=>{
    if (!state.pending && ['range','month'].includes(target.id)) {
      selectPeriod(target.id,target.value);
    }
  };
  root.onsubmit = async event=>{
    event.preventDefault();
    if (state.pending) return;
    const form=event.target;
    const fields=Object.fromEntries(new FormData(form));
    const {action,id}=form.dataset;
    if (form.id==='convert') {
      fields.source=fields.source.trim().toUpperCase();
      fields.target=fields.target.trim().toUpperCase();
      form.querySelector('output').textContent='';
      send('convert',fields,form);
    } else if (action==='import') {
      try {
        const file = fields.file;
        if (!/\.csv$/i.test(file.name) || file.size>data.csvBytes) {
          form.querySelector('[role=alert]').textContent='Choose a .csv file up to 1 MiB.';
          return;
        }
        const csv = new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
        if (form.isConnected && find('dialog').open && file===form.elements.file.files[0]) send('import',{csv,extension:'csv'},form);
      } catch {
        form.querySelector('[role=alert]').textContent='Could not read this file. Choose a UTF-8 CSV.';
      }
    } else if (action==='budget') send(action,{...fields,category:id},form);
    else if (action==='add') send(action,fields,form);
    else send(action,{...fields,id,revision:form.dataset.revision},form);
  };

  if (state.pending && data.reply?.token===state.pending.token) receive(data.reply);
  else if (!state.pending) render();
}
