# Expense Tracker security audit

## Release decision

**Keep this application on a trusted, single-user computer. Do not expose it through a public listener, tunnel, shared desktop or reverse proxy.** A client that reaches the application on loopback can view and change the whole ledger. Local binding, file permissions and browser defenses reduce exposure. They do not establish user identity.

No critical issue was confirmed for the documented local deployment. The highest priorities were access to the SQLite file and application code, shared-ledger exposure if deployed beyond the intended boundary, and vulnerable packaging tooling. No claim is made about compromise, exploitation or the absence of undiscovered issues.

## Scope and trust model

Reviewed the project tree, application code, component assets, test and seed scripts, configuration, requirements, documentation and installed package metadata. The virtual environment was assessed by package inventory, advisory checks and relevant Streamlit settings, without a line-by-line review of every third-party package. No Git repository or deployment manifests were present. Tests used in-memory databases, temporary SQLite files, synthetic form data and local or mocked transports. The existing ledger was never used for mutation tests.

- Python 3.11.9 runs Streamlit 1.68.0. The browser mounts five local JavaScript files and CSS. The Streamlit component trigger is the command boundary. There are no application-defined REST routes, separate API keys, payment integrations, background workers or application password flows.
- The application loads a single SQLAlchemy ledger and budgets into the browser. Navigation, filtering, CSV export and display happen there. CSV input travels as decoded text through the component. No server file path is derived from an upload. The only browser preference stored by the application in local storage is the theme.
- SQLite holds dates, descriptions, amounts, payment method labels, categories and limits. The database URL, rate service and currency settings come from trusted environment configuration. The seed script writes directly to the configured database. Use it only with a separate demo database.
- Local scikit-learn regression, anomaly detection and category suggestion use ledger data. No LLM, prompts, retrieval, model downloads, external tool execution or model-driven financial operations were found. The currency client sends the base code to the configured rate provider, without ledger entries or the amount.
- Relevant actors include another local account, a local process, a mistaken operator, a faulty rate service and an untrusted CSV author. The app relies on a trusted host, Windows account, Python environment, installation sources and operator configuration.

## Findings and verification

Severity is contextual to this project. Each entry identifies the evidence, necessary conditions, impact, recommended control and verification status. References labeled “before” refer to the inspected source before this change. Other line numbers refer to the hardened files. Confidence concerns the evidence for the condition, not whether anyone abused it.

### S01 — Broad Windows file permissions · High · High confidence

**Evidence and impact.** Windows access rules inherited by the project root, `app.py:1`, `src/actions.py:1`, `.env`, `.streamlit/config.toml:1`, `data/` and `data/expenses.db` included read access for Users and modify access for Authenticated Users. An account with effective access through these rules could read or change financial records or executable code. The SQLite location is selected in `src/config.py:9–12`. Filesystem rules have no source line.

**Control and status.** With explicit approval, the Windows permissions on the data directory and then the project root were restricted to the current account, Administrators and SYSTEM. An independent enumeration checked 20,493 security descriptors including the project root and found zero permission mismatches and zero unexpected owners. A read/write handle opened on the database without writing data. The data directory remains independently protected. The parent directory and drive were not changed. This is a host setting. Recheck it after any copy or restore. Accounts with administrator rights and processes already running as the owner remain trusted. No other user was impersonated.

### S02 — Single shared ledger without an enforced local boundary · High if shared · High confidence

**Evidence and impact.** Before, `.streamlit/config.toml:8–12` omitted the listener address and effective `server.address` was unset. The prior preview used a loopback command-line flag. No evidence established public exposure. Before, `app.py:33–64` dispatched writes and returned the full dataset without identity checks. `src/database.py:13–29` has no owner column. Anyone able to use the app shares all reads, exports and writes.

**Control and status.** Mitigated for the local target. `.streamlit/config.toml:9–22` binds to 127.0.0.1, limits WebSocket hosts, retains CORS and XSRF checks, uses strict XSRF cookies and disables static file serving and the agent API. `app.py:34–49` checks effective bind and host before reading or dispatching. `src/boundary.py:15–22` rejects unknown hosts and nonlocal bindings. Effective settings, policy tests and a browser start using the project configuration were checked. A host header is not an identity. **Open blocker for shared deployment.** Require authenticated server sessions and per-owner queries, changes, imports, exports and reports before sharing. The product has no accounts, session login, logout, token issuer or roles, so account enumeration, password storage and synthetic cross-account authorization tests do not apply. Independent sessions were used for consistency checks only.

### S03 — Installed packaging tool had published advisories · High for affected build workflows · High confidence

**Evidence and impact.** Installed metadata in `.venv/Lib/site-packages/setuptools-65.5.0.dist-info/METADATA` reported 65.5.0. This bootstrap dependency was outside the runtime declarations in `requirements.txt:1–7`. The advisory matches primarily concern processing untrusted packages or package sources. No request-time use of setuptools was found.

**Control and status.** Updated only the project environment's setuptools to 84.1.0, the highest required fixed version in the scan. Checked installed metadata, repeated pip-audit and ran pip check. Maintain patched bootstrap tools on each fresh installation. See dependency results below.

### S04 — Unbounded or ambiguous CSV parsing · Medium · High confidence

**Evidence and impact.** Before, `ui/controller.js:216–221` read the entire file. `src/services.py:98–123` built a pandas frame and dictionaries before validation. An uploaded duplicate amount header was accepted in a synthetic test. Ambiguous rows could be misinterpreted and large files consumed memory.

**Control and status.** Fixed for bounded imports. `src/config.py:16–17`, `src/boundary.py:39–56`, `src/services.py:149–191`, `ui/forms.js:24–32` and `ui/controller.js:222–237` limit files to 1 MiB, 5,000 rows and 32 unique named columns. The UI checks extension and size before reading. The server checks the declared extension, actual encoded size, CSV structure, required fields, row widths, encoding and values. File type declarations alone do not confer trust. Only accepted fields are persisted, in one transaction. No upload is saved to disk. Tests cover duplicates, invalid encoding, oversized and malformed input, valid quoting and rollback. Check CSV exports before sharing because downloaded files contain plaintext records.

### S05 — Incomplete command and amount validation · Medium · High confidence

**Evidence and impact.** Before, `src/actions.py:43–75` accepted loosely shaped commands and directly converted dates and IDs. `src/services.py:14–23` coerced values through float. A synthetic boolean was accepted as money. Invalid client input could corrupt values or cause unintended errors.

**Control and status.** Fixed at the application boundary. `src/boundary.py:25–56` validates command fields, types, IDs, request markers and edit versions. `src/services.py:22–54` uses exact decimal validation before retaining the existing float schema. The form and CSV paths share text and amount rules. Invalid types, malformed identifiers, control characters and excess precision were tested. Exact decimal storage remains a separate migration decision.

### S06 — Duplicate writes and stale forms · Medium · High confidence

**Evidence and impact.** Before, `app.py:33–42` echoed a request identifier without deduplication. Two identical synthetic add events produced two rows. Before, `src/services.py:43–56,78–86` wrote by ID or category alone, so a second tab could silently replace newer data.

**Control and status.** Mitigated. `src/boundary.py:59–103` serializes commands per session and remembers the most recent 128 successful write IDs. `ui/controller.js:28–40` generates independent request IDs. `ui/forms.js:36–46,75` carries the original version. `src/services.py:63–107,115–137` compares snapshot versions and performs conditional database writes. Tests cover replay, overlapping dispatch, stale edits, deletes and budget changes. The version marker detects conflicts, not ownership. Reopening the app, using a new request ID, or intentionally importing the same file twice can still create duplicate entries. Check the ledger after an ambiguous timeout. Use durable idempotency records if introducing distributed clients.

### S07 — Error and log disclosure risk · Medium · High confidence in code path

**Evidence and impact.** Before, `app.py:37–42,50–55` returned arbitrary ValueError text and logged full exceptions. A test confirmed invalid dates appeared in the raw exception text. Streamlit's error-detail setting was full. A driver failure could expose details to the UI or logs. No actual credential leak was established.

**Control and status.** Mitigated in the reviewed paths. Only explicit validation errors reach the client. `src/boundary.py:79–103` and `app.py:49–57` log exception classes. `src/database.py:33–35` hides SQL parameters and `.streamlit/config.toml:10` suppresses client exception details. A synthetic private marker was absent from the reply and captured application log. Third-party, OS and proxy logging remain operational responsibilities.

### S08 — Unbounded expensive operations · Medium · High confidence

**Evidence and impact.** Before, `src/actions.py:32–41,59–75` could repeatedly run imports, local model fitting and rate lookups without application quotas. The framework's message and widget limits were 200 and 25 MB respectively. A large or frequently refreshed ledger increases CPU and memory use.

**Control and status.** Mitigated. `src/boundary.py:68–96` allows 90 admitted commands and 20 expensive commands per rolling minute per session. Rate-limit recovery was tested with a synthetic clock. `.streamlit/config.toml:20–22` limits messages, widget state and uploads. `ui/charts.js:87–100` aggregates weekday amounts in one pass. Quotas do not cover new sessions, normal page loads or overall ledger size. The browser still receives all rows. Introduce server-side paging, aggregation and shared resource controls before scaling.

### S09 — Over-trusting exchange responses · Medium · High confidence

**Evidence and impact.** Before, `src/currency.py:6–13` followed redirects and read a full JSON response without a size ceiling or validating rate values. The endpoint is operator-configured, and the user supplies a currency code. No user-controlled URL or confirmed SSRF was found. A faulty upstream could nevertheless return malformed data or misdirect requests.

**Control and status.** Hardened `src/currency.py:14–41` requires an operator-configured HTTPS endpoint, rejects redirects and embedded credentials, limits decoded response bytes to 128 KiB, checks currency keys and positive finite rates and retains a request timeout. Mock tests cover the normal contract, redirects, malformed and oversized responses. The browser tested same-currency conversion and a deliberately unavailable local service. No third-party service was tested during this security audit. The provider's accuracy is outside the app's control.

### S10 — Ranged dependencies without a reproducible runtime lock · Medium · High confidence

**Evidence and impact.** Before, only seven direct ranges in `requirements.txt:1–7` controlled installation. Rebuilding could resolve different transitive versions. **Control and status.** Added `requirements-win-py311.lock:1–43` from the installed runtime dependency closure. A hash-required wheels-only pip dry run verified resolution and artifacts. Use the lock in the README on Windows x64 with CPython 3.11. Other targets need separately validated locks. The lock does not retroactively establish provenance of files already present on disk.

### S11 — Incomplete source-control exclusions · Low · High confidence

**Evidence and impact.** Before, `.gitignore:1–6` covered the base environment file and database files but omitted environment variants, Streamlit secrets, keys, backups and CSV exports. A future commit could include these files. **Control and status.** Expanded `.gitignore`. The local environment files were empty. A pattern check over application text, config, documentation and the local log yielded no credential candidates. No Git metadata was available to verify tracked files or history, and ignore rules do not protect existing commits. No credential rotation was performed or identified as required by this snapshot. Audit history and rotate any discovered exposed credentials at their issuer.

### S12 — Missing browser response headers · Low locally, unresolved before shared deployment · High confidence

**Evidence and impact.** The local Streamlit root returned HTTP 200 without Content-Security-Policy, X-Frame-Options, X-Content-Type-Options, Referrer-Policy, Permissions-Policy or Strict-Transport-Security. No custom HTTP layer or deployment proxy was found in `.streamlit/config.toml:1–25` or `app.py:23–31`. There is no confirmed framing incident. Browser defenses would be incomplete for an exposed origin.

**Control and status.** Open. Keep the listener local. A separately approved HTTPS gateway must supply and test appropriate headers, including CSP frame-ancestors and content rules compatible with Streamlit, before any remote release. HSTS belongs on a stable HTTPS origin. No proxy infrastructure or misleading HTML-only header substitutes were added.

## Checks without a confirmed application vulnerability

- SQLAlchemy statements use expressions and bound parameters. No browser-selected SQL fragments, shell commands, dynamic imports, uploaded executable files, unsafe object loaders or user-chosen server file paths were found. Configuration URLs remain trusted administrator inputs.
- Dynamic component HTML uses local templates and the escaping helper in `ui/shared.js:2–4`. The browser test confirmed that a synthetic markup-like description rendered as text. Export quotes cells and prefixes formula-like text in `ui/forms.js:53–67`. This was a source review, not a guarantee about all spreadsheet applications.
- The app does not persist an uploaded file, filename or payment credentials as separate fields. Descriptions can still contain sensitive data. Expense deletion is supported. No account erasure system, data retention job, backup service or restore mechanism was found. Deletion is not secure erasure of old exports, backups or database pages.
- No app-controlled encryption at rest was found. Machine-level disk encryption and backup protections were not verified. Protect the Windows account, use a private encrypted storage location and safeguard exports separately.
- The model output is advisory. Suggestions populate an editable field and require a separate user save. No model is authorized to change data. Imported data can still bias local estimates and suggestions. Do not treat forecasts or anomalies as verified facts.

## Test and dependency record

| Check | Actual result |
| --- | --- |
| Existing suite before edits | 10 tests passed. Dependency consistency check passed. |
| Final Python suite | 24 passed, including 14 new security checks in `tests/test_security.py`. No skips reported. |
| Browser regression suite | Passed with a disposable ledger and local Chromium. Covered empty state, CRUD, cancellation, reload, CSV validation, import, export, literal search, sorting, pagination, theme, spending drilldowns, category suggestion, budgets, forecasts, weekday reporting, same-currency conversion and unavailable service handling. Tested widths from 320 to 1440 pixels. |
| Static checks | JavaScript module syntax passed. Bandit 1.9.4 scanned application, scripts and tests with zero scanner errors. 0 high, 1 medium and 10 low alerts, reviewed below. |
| Package scan | pip-audit 2.10.1 examined 51 installed distributions. Initially 9 records in setuptools 65.5.0, representing 5 distinct advisory IDs. After the change to 84.1.0, 51 checked, 0 skipped, 0 known advisories reported. |
| Package consistency | pip check passed. The new 42-package lock passed a fresh-resolution pip dry run with hashes and wheels required. This was not a clean-room installation. |
| Access and configuration | Unit checks covered local and rejected addresses and hosts. Streamlit's effective settings were inspected. A local browser startup passed using the project binding. Read-only preview check passed after the database permission change. No real user records were used for write tests. |

**Bandit disposition.** B104 is a negative unit-test input in `tests/test_security.py:32`, not a network bind. B106 at `src/forecast.py:50` refers to the vectorizer's token pattern, not a credential. B404 and B603 at `tests/browser_flows.py:6,210` refer to the local test server subprocess. It uses a fixed argument list with a trusted test interpreter and no shell. B101 covers seven test assertions. Run browser tests without Python optimization. No alerts were suppressed.

**Advisory detail.** The scanner reported PYSEC-2022-43012, PYSEC-2025-49, PYSEC-2026-1918 and PYSEC-2026-3447 twice each, and GHSA-xmj3-9gf7-h52w once. The version check also showed newer pandas 3.1.2 and setuptools 84.2.1. Retained pandas 2.3.3 within the declared range and chose the lowest setuptools release clearing the scan. Matplotlib, seaborn and their extra dependencies remained in the existing development environment but are excluded from the runtime lock. No packages were removed. The scan covers Python distributions, not the interpreter, embedded JavaScript, OS libraries, browser binary or future advisories.

## Final review and deployment checklist

A second manual review revisited access checks, repeated commands, stale writes, data sent to the browser, file limits and logging. It found the overlapping-command window and stale budget changes. Added a per-session lock and atomic budget checks, then ran the new regressions and the full browser suite again. No outside assessor or production system was involved.

**For the current local installation**

- [x] Bind to loopback, restrict WebSocket hosts, keep XSRF and CORS protections active, and disable unused serving features.
- [x] Restrict project and data permissions on this Windows machine and verify effective file access rules.
- [x] Check the installed Python dependencies, lock runtime wheels, and run the regression suites.
- [ ] Keep backups and downloaded files in separate access-controlled, encrypted storage. Define retention and test restoration on a disposable copy.
- [ ] Use a maintained patched Python build, verify OS updates and disk encryption, and review permissions again after copying the project. Rebuild from the lock in a clean environment for release.
- [ ] Before publishing source, check the real Git history, staged files and hosting settings. Use a secret manager for any future production credentials.

**Release blockers for any shared deployment**

- [ ] Approve the identity design and data migration first. Add server-authenticated identities, logout, expiry and per-owner enforcement for every read, write, import, export and analytical operation. Test with two synthetic owners and unauthenticated sessions.
- [ ] Keep the app inaccessible directly. Terminate TLS at a trusted gateway, validate host and origin, configure secure cookies, restrict framing, set tested browser headers and confirm WebSocket protection.
- [ ] Apply per-principal and aggregate throttling, durable idempotency, bounded queries, model workload limits, monitoring and privacy-safe audit logs. Test recovery from service and database outages.
- [ ] Establish least-privilege database credentials, schema migrations, encryption, deletion policy, restore drills and ongoing dependency review. Validate a staging deployment independently before release.

## Review references

The control mapping uses [OWASP Top 10 2025](https://top10.owasp.org/2025/) for access, configuration, supply chain, integrity and exception handling. [OWASP API Security Top 10 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) informed the component and upstream API review, particularly authorization, resource consumption and external data. [OWASP File Upload guidance](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) informed the upload limits. The [OWASP LLM Top 10](https://genai.owasp.org/llm-top-10/) was screened for applicability. LLM-specific prompt and agent risks do not apply to the inspected implementation. [Streamlit configuration reference](https://docs.streamlit.io/develop/api-reference/configuration/config.toml) was cross-checked against the installed package. This is a scoped review, not a compliance certification.
