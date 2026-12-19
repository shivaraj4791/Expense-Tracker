# Expense Tracker product audit

The main task is to review a month, understand what drove the total and correct individual expenses. The previous interface gave six visual summaries more space than the records needed to answer those questions.

## Findings and decisions

| Priority | Observed problem | Change |
| --- | --- | --- |
| High | Canceling deletion also closed the editor. Unsaved changes disappeared. | Keep the editor mounted. Both Cancel and Escape restore the draft. Focus starts on Cancel. |
| High | A smooth line connected separate monthly totals. Empty months appeared as zero spending. The current month looked complete. | Use bars anchored at zero, label months in progress and mark gaps as missing entries. Selecting a populated bar opens its rows. |
| High | The same Export CSV label downloaded three different sets of records. | Name the export scope on each page and test row counts, including multi-page exports. |
| High | Leaving Transactions cleared the user's search and filters. | Keep them during navigation. A deliberate drilldown or Reset changes the selection. |
| Medium | Four equal summary cards competed for attention. Sparklines had different scales and meanings. | Lead with total spending. Show the comparison, daily average and count as text. Remove sparklines and the repeated boxes. |
| Medium | Colors in the donut changed with rank and disagreed with category badges. Two unrelated controls said View all. | Rank categories by amount, show each share explicitly and open matching records on selection. Use separate controls for expanding the list and viewing transactions. |
| Medium | Recent transactions were well below the fold on phones. | Put recent entries directly after the summary on small screens. Retain the date, category and payment method in the second line. |
| Medium | Blank data still produced several zero metrics and a generic receipt icon. | Provide entry and import actions. Distinguish an empty ledger, a month with no entries, an invalid date range and a search with no matches. |
| Medium | An unrecognized description and insufficient training history produced the same guidance. | Tell the user whether more history is needed or a different description may help. |
| Medium | Some requests could leave controls disabled indefinitely. A failed save is risky to repeat. | Show pending states, preserve input on validation errors and distinguish a timeout with an unknown save outcome from a failed lookup. |
| Medium | Changing the weekday reporting month rebuilt the currency form. | Refresh only the weekday table. Preserve the entered amount and conversion. |
| Medium | Python tests could pass while the browser component failed to render. | Add a separate Playwright test with a disposable ledger and a browser console error check. |

## Design system

The CSS variables in `ui/styles.css` define light and dark surfaces, text, dividers, focus, action and error colors. Green identifies actions and selected data. Text and numbers carry meaning independently of color. A serif heading identifies the month or page. System sans-serif text and tabular digits keep rows readable. Spacing follows 4, 8, 16, 24 and 32 pixel steps. Rules separate sections. Only controls, menus and dialogs use bounded surfaces.

The overview uses the recorded amounts from the ledger. Category ranking replaces the separate top-category card. A month containing future dates uses the label “Total recorded”. Forecasts remain estimates from past months with entries. Unusual amounts are candidates for review and do not establish an error.

## Verification and limits

The browser suite covers empty data, field validation, adding and editing, reload persistence, both ways to cancel deletion, confirmed deletion, CSV validation and import, export scopes, filters, sorting, pagination, category suggestions, month and category drilldowns, budget creation and removal, forecasts, unusual spending, weekday reports, currency conversion and failure handling, and theme persistence. It checks page width and button labels at 320, 375, 768, 1024 and 1440 pixels in Chromium. The separate unit suite exercises service validation, CSV dates and rollback, forecasting, suggestion behavior and currency logic.

The application is still designed for one local user. The browser receives the complete ledger on refresh. Server-side filtering and pagination would be appropriate for large ledgers. Amounts still use the existing floating-point database columns. Changing persistence would require a migration and reconciliation. A CSV imported twice still appends duplicates. Keyboard checks and viewport tests do not cover every assistive technology or browser.
