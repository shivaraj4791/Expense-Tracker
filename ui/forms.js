function expenseFields(data, row) {
  return `<div class="pair">
    <label>Amount (${esc(data.currency)})<input autofocus required type="number" inputmode="decimal" min="0.01" step="0.01"
      max="999999999999.99" name="amount" placeholder="0.00" value="${row?.amount ?? ''}"></label>
    <label>Date<input type="date" name="date" value="${row?.expense_date || data.today}" min="1678-01-01" max="2261-12-31" required></label>
    </div>
    <label>Description (optional)<input name="description" maxlength="200" placeholder="e.g. Groceries" value="${esc(row?.description)}"></label>
    <div class="pair"><label>Category<select name="category">${options(data.categories,row?.category)}</select></label>
      <label>Payment method<select name="method">${options(data.methods,row?.payment_method)}</select></label></div>
    ${button('suggest','Suggest category',null,'link')}<output></output>`;
}

function openForm(root, data, action, id) {
  const dialog = root.querySelector('dialog');
  const row = action==='edit' ? data.rows.find(r=>r.id===Number(id)) : null;
  let fields, heading, submit, extra = '';
  switch (action) {
    case 'add':
    case 'edit':
      heading = row ? 'Edit expense' : 'Add expense';
      fields = expenseFields(data,row);
      submit = row ? 'Save changes' : heading;
      if (row) extra = button('confirm','Delete','trash','link danger',id);
      break;
    case 'import':
      heading = 'Import CSV';
      fields = `<p>Use <b>date</b> (YYYY-MM-DD or DD/MM/YYYY), <b>amount</b> and <b>category</b>.
        You can also include <b>description</b> and <b>payment_method</b>.</p>
        <label>UTF-8 CSV · up to 1 MiB and ${data.csvRows.toLocaleString('en-US')} rows<input type="file" accept=".csv,text/csv" name="file" required></label>
        <p>Each row adds an expense. Importing the same file again creates duplicates.</p>`;
      submit = 'Import expenses';
      break;
    case 'budget': {
      heading = 'Monthly budget';
      const limit = Object.hasOwn(data.budgets,id) ? data.budgets[id] : '';
      fields = `<input type="hidden" name="previous" value="${esc(limit || 0)}"><label>${esc(id)} limit (${esc(data.currency)})<input autofocus required type="number" min="0"
        max="999999999999.99" step="0.01" name="limit" placeholder="0.00" value="${limit}"></label>
        <p>Enter 0 to remove this monthly limit.</p>`;
      submit = 'Save budget';
      break;
    }
    default: return;
  }
  dialog.innerHTML = `<div class="dialog-head"><h2 id="dialog-title">${heading}</h2>
      ${button('cancel','Close','close','plain','',true)}</div>
    <form data-action="${action}" data-id="${esc(id)}" data-revision="${esc(row?.revision)}">${fields}
      <div role="alert"></div><div class="buttons">${extra}${button('cancel','Cancel')}
      <button class="primary">${submit}</button></div></form>`;
  dialog.showModal();
  dialog.querySelector('[autofocus]')?.focus();
}

function download(rows) {
  const cell = text => {
    const value = String(text);
    // Neutralize spreadsheet formulas in user-provided text.
    const safe = /^\s*[=+@-]/.test(value) ? "'"+value : value;
    return '"'+safe.replaceAll('"','""')+'"';
  };
  const csv = ['id,date,amount,category,description,payment_method',...rows.map(r=>
    [r.id,r.expense_date,r.amount.toFixed(2),r.category,r.description,r.payment_method].map(cell).join(','))];
  const link = document.createElement('a');
  link.download = 'expenses.csv';
  link.href = URL.createObjectURL(new Blob(['\uFEFF'+csv.join('\r\n')], {type:'text/csv;charset=utf-8'}));
  link.click();
  setTimeout(()=>URL.revokeObjectURL(link.href),1000);
}

// Keep the editor mounted during confirmation so Cancel and Escape restore its draft.
function confirmDelete(dialog,data,id) {
  const row = data.rows.find(r=>r.id===Number(id));
  dialog.querySelector('form').hidden = true;
  dialog.querySelector('h2').textContent = 'Delete expense?';
  dialog.insertAdjacentHTML('beforeend',`
    <form data-action="delete" data-id="${row.id}" data-revision="${esc(row.revision)}">
      <p>Delete <b>${esc(row.description||row.category)}</b> for ${money(data,row.amount)} on
      ${dateLabel(row.expense_date)}? This cannot be undone.</p>
      <div role="alert"></div>
      <div class="buttons">${button('cancel','Cancel')}<button class="delete">Delete expense</button></div>
    </form>`);

  dialog.lastElementChild.querySelector('button').focus();
}

function cancelDialog(dialog) {
  const confirmation = dialog.querySelector('form[data-action=delete]');
  if (!confirmation) return dialog.close();
  confirmation.remove();
  dialog.querySelector('h2').textContent = 'Edit expense';
  dialog.querySelector('form').hidden = false;
  dialog.querySelector('[data-action=confirm]').focus();
}
