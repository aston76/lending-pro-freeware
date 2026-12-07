<p align="center">
  <a href="docs/screenshots/banner.png"><img src="docs/screenshots/banner.png" alt="Lending Pro Freeware"></a>
</p>

<p align="center">
  <a href="https://github.com/aston76/lending-pro-freeware/releases"><img alt="Version" src="https://img.shields.io/badge/version-1.7.0-1769aa"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-34C759"></a>
  <img alt="Platform" src="https://img.shields.io/badge/platform-macOS%2015%2B%20Apple%20Silicon%20%7C%20Windows%20x64%20(1.6.0)-000000">
  <img alt="Offline" src="https://img.shields.io/badge/offline--first-FF9F0A">
  <img alt="Interface languages" src="https://img.shields.io/badge/interface%20languages-7-0E6B5A">
  <img alt="Currencies" src="https://img.shields.io/badge/currencies-54-0A84FF">
  <img alt="Donation languages" src="https://img.shields.io/badge/donation%20languages-17-BF5AF2">
  <img alt="Tests" src="https://img.shields.io/badge/tests-passing-34C759">
</p>

<p align="center"><em>A free, private, offline-first desktop app for lenders, moneylenders, cooperatives and microfinance agents — manage clients, loans, repayments, collections, penalties and documents, with no subscription, no cloud lock-in and no telemetry.</em></p>

<p align="center">
  <a href="https://github.com/aston76/lending-pro-freeware/releases/download/v1.7.0/Lending-Pro-Freeware-macOS-arm64.dmg"><strong>Download macOS 1.7.0 (Apple Silicon)</strong></a> &nbsp;·&nbsp;
  <a href="https://github.com/aston76/lending-pro-freeware/releases/download/v1.7.0/Lending-Pro-Freeware-macOS-arm64.dmg.sha256">Mac SHA-256</a> &nbsp;·&nbsp;
  <a href="https://github.com/aston76/lending-pro-freeware/releases/download/v1.6.0/Lending-Pro-Freeware-Windows-x64.zip">Windows x64 1.6.0</a> &nbsp;·&nbsp;
  <a href="https://github.com/aston76/lending-pro-freeware/releases/download/v1.6.0/Lending-Pro-Freeware-Windows-x64.zip.sha256">Windows SHA-256</a> &nbsp;·&nbsp;
  <a href="https://github.com/aston76/lending-pro-freeware/issues/10">Help test Windows 1.7.0</a> &nbsp;·&nbsp;
  <a href="docs/SCREENSHOTS.md">Screenshots</a>
</p>

<p align="center">
  <sub>Animated tour — Dashboard · Loans · Payments · Client profile</sub><br>
  <a href="docs/screenshots/dashboard-demo.png"><img src="docs/screenshots/demo.gif" alt="Lending Pro Freeware animated tour" width="720"></a>
</p>

<p align="center">
  <sub>Optional per-profile startup login</sub><br>
  <a href="docs/screenshots/login-screen.png"><img src="docs/screenshots/login-screen.png" alt="Optional startup login screen with local profile protection" width="720"></a>
</p>

---

Lending Pro Freeware is the complete, no-nonsense tool for anyone who lends money and needs a clean, professional ledger. Track every client, loan, payment and overdue balance in one place. Generate signed contracts and receipts as PDF in one click. Scan both sides of a borrower's identity document and review locally recognized fields before saving. Send collection reminders. Everything stays on your computer — your data never leaves the machine unless you choose to back it up.

It pairs the polish and speed of a modern macOS app with cent-exact accounting and true privacy.

## What's new

Le détail complet de toutes les nouveautés est disponible dans [NOUVEAUTES.md](NOUVEAUTES.md).

| Version | Highlights |
| --- | --- |
| **1.7.0** | Full interface translation in English, French, Spanish, German, Portuguese, Filipino and Chinese; 54 currencies with correct 0/2/3-decimal handling; new Lending Pro logo and icons; local-date and refinance/rounding fixes. |
| **1.6.0** | Local front/back identity OCR with MRZ reading, physical-scanner support, document vault and local document-consistency analysis. |
| **1.5.1** | Complete public-release audit: full JSON backup coverage, reproducible demo resets, privacy-hardened sample data, patched frontend dependency and corrected mobile/hidden-control behavior. |
| **1.5.0** | New international Lending Pro identity, matching macOS/Windows/web icons, and an optional per-profile login screen with PBKDF2 password protection, session locking and failed-attempt cooldown. |
| **1.4.0** | Guarantors and signatures, structured collateral registry, extended KYC, daily/weekly/biweekly/monthly schedules, disclosed fees and net disbursement, effective APR, automatic late penalties, collectors, PAR/aging and post-default recovery reporting. |
| **1.3.2** | Light theme by default, dark theme preserved as an option, corrected theme toggle, and a complete light-mode screenshot gallery. |
| **1.3.1** | Donation reminder limited to once every 7 days, then once every 90 days after local donation confirmation; simplified local-only donation logic. |
| **1.3.0** | One-command checksum-verified macOS installer, 22 currencies, worldwide address search, international phone numbers, and localized donation prompts. |

The GitHub project now also includes the official product banner, an animated application tour, nine full-resolution workflow screenshots, detailed feature documentation, targeted repository topics, and a Ko-fi Sponsor link.

## Why Lending Pro Freeware

- **100% offline and private.** No cloud account, no remote server and no analytics. An optional local profile login can protect access at startup.
- **Free forever, no catches.** No trial, no paywall, no locked features. A voluntary donation is the only ask.
- **Built for the field.** Webcam capture, signatures, ID documents, SMS reminders and a collection calendar designed for daily rounds.
- **Cent-exact money.** Every schedule is computed with Decimal math, reconciled to its totals, and never drifts on rounding.
- **Truly international.** The whole interface in 7 languages, 54 currencies (USD, EUR, PHP, GBP, CHF, INR, JPY, KWD and more), worldwide addresses, international phone numbers, and donation prompts localized in 17 languages.
- **Apple-grade UI.** A calm, dense, professional workspace in light or dark theme — no marketing fluff, built to work in.

## Feature tour

| Area | What it does |
| --- | --- |
| **Dashboard** | Live portfolio overview: active capital, interest collected, default rate, total clients, today's collections and recent payments. |
| **Clients** | Full borrower profiles with local front/back identity OCR, photo, rating, contact, monthly income, documents and loan history. |
| **Loans** | Fixed-rate and declining-balance schedules, daily/weekly/biweekly/monthly frequencies, disclosed fees, net disbursement, effective APR, status tracking, extensions and rollovers. |
| **Payments** | Partial payments with smart allocation, voids with audit trail, multiple methods (cash, GCash, bank transfer, check). |
| **Collections** | Monthly calendar of due dates, "who pays on day X" analytics, and monthly earnings trends. |
| **Penalties** | Per-loan penalties with reason, notes and status, rolled into the client balance. |
| **Risk & recovery** | PAR 1/30/60/90, aging buckets, portfolio yield, post-default recovery rate and collector performance. |
| **Security** | Optional local login at startup, PBKDF2 password hashing, session locking, structured guarantors/co-makers with signatures and collateral lifecycle tracking. |
| **Alerts & SMS** | Automatic overdue detection with severity tiers, one-tap SMS via Twilio or Semaphore, and editable templates. |
| **Commissions** | Track referral commissions between clients and mark them paid. |
| **Documents** | Attach contracts, IDs and files per client; locally analyze selected PDFs/images for source-backed inconsistencies; rename, delete or batch-print. |
| **Exports** | One-click Excel workbooks (full or selective) and professional PDFs: contracts, receipts, amortization schedules. |
| **Backup** | Automatic local backup on every close, manual backups, Google Drive sync, and point-in-time restore. |
| **Profiles** | Multiple isolated profiles (e.g. separate lenders), each with independent password and optional login-at-startup policy. |

### Live webcam capture & identity verification

Onboarding a borrower takes seconds. From any client profile you can capture identity material directly from the Mac camera:

- **Profile photo** — a live camera window opens; press Space to capture, Esc to cancel.
- **ID document photo** — same live capture flow, saved as the client's ID.
- **Digital signature** — a touch/mouse signature pad records the borrower's handwritten signature.
- **Document uploads** — attach arbitrary files (contracts, collateral photos, utility bills).
- **Physical document scanner** — from an existing client file, use a USB or network scanner at 300 dpi; pages are named with the client, stored locally and analyzed automatically. macOS uses the native Image Capture scanner interface and Windows uses WIA.

When creating a client, the new **Scan identity document** panel accepts a camera capture or PNG/JPEG/WebP image for both the front and back. Before OCR, the app tests all four reading orientations, detects the document edges, corrects perspective, crops excess background and applies restrained local contrast, denoising and sharpening. The camera requests autofocus, keeps the document frame red until contour, light and sharpness checks pass, turns it green when stable, then selects the best of several local frames automatically. When both sides contain recognizable markers, a reversed front/back order is corrected automatically. OCR then runs entirely on the local CPU with bundled models. It can prefill the name, document type and number, date of birth, expiry, nationality, gender and address. Passport, visa and machine-readable ID values are checked against MRZ check digits before autofill; Philippine PhilID/PhilSys, driver's licence, ACR I-Card, UMID, SSS and PRC labels and Swiss identity, residence and driving documents are also recognized. Unknown layouts use a conservative multilingual label-and-position fallback so standard fields can still be proposed without inventing missing values.

The operator must review every recognized value and the suggested front/back order before creating the client. A document name is required when images are attached; the corrected images remain in the client vault as separate **Front** and **Back** entries under that name. If a sufficiently clear face is found on the confirmed front side, the lightweight YuNet detector from the official OpenCV Model Zoo creates a local 4:5 portrait crop and assigns it to the profile when no profile photo already exists; it never creates a face embedding and never silently replaces an existing profile photo. Image enhancement improves readability but does not reconstruct missing detail. OCR assists data entry and does not authenticate a document or replace KYC verification.

Captures are stored locally per client and appear in their document vault and on generated PDFs. On macOS, camera access stays in the signed application process so the system permission can be retained instead of being requested by a new child process for every scan. Local backups include the managed media archive as well as SQLite, Excel and JSON; Google Drive sync uploads the same complete backup set only when explicitly requested.

### Local document consistency analysis

From an existing client profile, **Analyze documents** can read selected PDFs and images entirely on the device. PDFs with a text layer are extracted directly; scanned PDFs and image pages use the same local OCR runtime. Each report compares only explicit facts such as the client's name, identity number, birth date, address, employer, expiry date and comparable income labels. Every alert includes the source document, page number and excerpt so an operator can verify it.

The same check starts automatically after a supported PDF/image upload or an identity scan. A dynamic 0–100 documentary-reliability score is recalculated from objective evidence, cross-document corroboration and explicit inconsistencies. When evidence is missing or conflicting, the profile shows a short prioritized checklist and a guarded decision path: standard review, conditional review, more information, identity hold or manual exception. It measures the quality and consistency of the file—not the worth or honesty of the person—and never approves, rejects or changes loan terms automatically.

Reports are retained in the client history and included in database/JSON backups. A clean report means only that no explicit mismatch was found in readable content: it does not authenticate a document, infer deception, or make a credit decision. Unreadable, unsupported or truncated pages are reported as warnings rather than treated as negative client evidence.

<p align="center">
  <a href="docs/screenshots/client-detail.png"><img src="docs/screenshots/client-detail.png" width="860" alt="Client profile with photo, DTI, documents and signature"></a>
</p>

### Built for any country

The full interface is available in **English, French, Spanish, German, Portuguese (Brazil), Filipino and Chinese (Simplified)** — menus, forms, dialogs and messages switch instantly from Settings → Interface Language, and dates and amounts follow the chosen locale.

Choose from **54 currencies** — USD, EUR, GBP, CHF, CAD, AUD, NZD, JPY, CNY, HKD, TWD, KRW, SGD, MYR, THB, IDR, VND, PHP, INR, PKR, BDT, LKR, NPR, AED, SAR, QAR, KWD, BHD, OMR, JOD, ILS, TRY, EGP, MAD, NGN, GHS, KES, ZAR, XOF, XAF, MXN, BRL, ARS, CLP, COP, PEN, SEK, NOK, DKK, PLN, CZK, HUF, RON and UAH — with correct decimals (0 for JPY, KRW, VND, IDR, CLP, HUF, TWD, XOF, XAF; 3 for KWD, BHD, OMR, JOD). The selected currency flows consistently through the UI, SMS, PDF contracts, receipts and Excel exports. Donation prompts are available in **17 languages**, while worldwide address search and international phone numbers make the application usable across countries.

## Design direction

The new Lending Pro identity — a ring of eight repayment segments around the L — ships in the 1.7.0 macOS app. Windows downloads remain on 1.6.0. The next interface redesign is drawn in Penpot; these boards are the reference for upcoming releases, not the current UI.

<p align="center">
  <a href="docs/redesign/01-tournee-du-jour.png"><img src="docs/redesign/01-tournee-du-jour.png" width="860" alt="Redesign board: daily collection run"></a>
</p>

<table>
  <tr>
    <td width="50%" align="center"><a href="docs/redesign/00-logo-et-identite.png"><img src="docs/redesign/00-logo-et-identite.png" alt="Logo and identity"></a><br><sub>Logo and identity</sub></td>
    <td width="50%" align="center"><a href="docs/redesign/03-fiche-client.png"><img src="docs/redesign/03-fiche-client.png" alt="Client profile redesign"></a><br><sub>Client profile</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/redesign/04-prets.png"><img src="docs/redesign/04-prets.png" alt="Loans redesign"></a><br><sub>Loans</sub></td>
    <td width="50%" align="center"><a href="docs/redesign/07-connexion.png"><img src="docs/redesign/07-connexion.png" alt="Login redesign"></a><br><sub>Login</sub></td>
  </tr>
</table>

## Screenshots

The animated tour plays at the top of this page. Click any image for full resolution; the complete set is in [docs/SCREENSHOTS.md](docs/SCREENSHOTS.md).

<table>
  <tr>
    <td width="50%" align="center"><a href="docs/screenshots/dashboard-demo.png"><img src="docs/screenshots/dashboard-demo.png" alt="Dashboard"></a><br><sub>Dashboard overview</sub></td>
    <td width="50%" align="center"><a href="docs/screenshots/loans.png"><img src="docs/screenshots/loans.png" alt="Loans"></a><br><sub>Loan agreements</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/screenshots/payments.png"><img src="docs/screenshots/payments.png" alt="Payments"></a><br><sub>Payment history</sub></td>
    <td width="50%" align="center"><a href="docs/screenshots/collections.png"><img src="docs/screenshots/collections.png" alt="Collections"></a><br><sub>Collection calendar & earnings</sub></td>
  </tr>
  <tr>
    <td width="50%" align="center"><a href="docs/screenshots/client-detail.png"><img src="docs/screenshots/client-detail.png" alt="Client profile"></a><br><sub>Client profile & camera</sub></td>
    <td width="50%" align="center"><a href="docs/screenshots/settings.png"><img src="docs/screenshots/settings.png" alt="Settings"></a><br><sub>Currencies & languages</sub></td>
  </tr>
</table>

## Download for macOS (Apple Silicon, macOS 15 or later)

1. Download the [1.7.0 DMG](https://github.com/aston76/lending-pro-freeware/releases/download/v1.7.0/Lending-Pro-Freeware-macOS-arm64.dmg) and the [published SHA-256](https://github.com/aston76/lending-pro-freeware/releases/download/v1.7.0/Lending-Pro-Freeware-macOS-arm64.dmg.sha256) into the same folder. From that folder, verify the download with `shasum -a 256 -c Lending-Pro-Freeware-macOS-arm64.dmg.sha256`.
2. Open the DMG, drag the app into Applications and open it from there.
3. This build is not notarized. If Gatekeeper blocks it, and only if you trust the official download and the checksum matched, use **System Settings → Privacy & Security → Open Anyway** (*Réglages Système → Confidentialité et sécurité → Ouvrir quand même*). Follow the [Apple instructions](https://support.apple.com/en-us/102445). This is an exception for this app only; leave Gatekeeper enabled.

## Download for Windows x64

**1.6.0 is the latest Windows release.** No Windows build is published for 1.7.0. [Help test the Windows candidate](https://github.com/aston76/lending-pro-freeware/issues/10).

Download the [1.6.0 ZIP](https://github.com/aston76/lending-pro-freeware/releases/download/v1.6.0/Lending-Pro-Freeware-Windows-x64.zip) and extract the entire archive. Open `Lending Pro Freeware.exe` in the extracted folder. Keep the accompanying files in place.

Run `Get-FileHash -Algorithm SHA256 .\Lending-Pro-Freeware-Windows-x64.zip` in PowerShell and compare it with the [published SHA-256](https://github.com/aston76/lending-pro-freeware/releases/download/v1.6.0/Lending-Pro-Freeware-Windows-x64.zip.sha256).

## macOS from source

Alternatively, download the [tagged 1.7.0 source archive](https://github.com/aston76/lending-pro-freeware/archive/refs/tags/v1.7.0.zip) and follow the [source instructions](#run-from-source) from the extracted folder.

## Run from source

Requirements: Python 3.11+, Node.js 22+, and the native dependencies required by pywebview.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-dev.txt
npm ci
npm run build:css
python main.py
```

Quality gates:

```bash
npm run check   # Python compile + JS syntax
npm test        # pytest suite; automatically uses .venv/venv when present
```

The same checks run on every push and pull request via GitHub Actions.

The 1.5.1 verification record is available as a [GitHub-readable audit](docs/AUDIT_2026-08-13.md) and a [self-contained portable report](docs/AUDIT_2026-08-13.html).

## Privacy and security

- **No telemetry, no analytics, no tracking.** Nothing about you or your clients is ever sent anywhere.
- Client records, settings, photos and signatures stay in the local application data directory.
- Databases, exports, backups, credentials, logs and build artifacts are excluded from Git.
- Map, SMS, Google Drive and donation links use the network only when you actively use that feature.

See [SECURITY.md](SECURITY.md) for responsible vulnerability reporting.

## Who it's for

Independent lenders and moneylenders, microfinance agents, cooperatives, pawnshops, salary-deduction lenders, informal credit groups, and anyone who needs a reliable, private, professional way to track loans and collections — without paying monthly for a cloud SaaS.

## Support the project

Lending Pro Freeware is free forever. If it helps your business, a donation of **€5 or more** on [Ko-fi](https://ko-fi.com/astonswissapp) keeps it maintained. The dashboard keeps a **Don** button; the gentle reminder appears at most weekly, or every 90 days after you confirm a donation, and stays entirely on your device.

## Contributing

Bug reports and focused pull requests are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) before submitting a change.

## License

Released under the [MIT License](LICENSE). Copyright © 2026 Aston Swiss App.

<details>
<summary><b>Search keywords</b></summary>

loan management software · moneylender software · lending app · microfinance management · repayment tracker · collection management · amortization schedule · borrower management · offline lending software · macOS loan manager · private lending tool · debt collection app · client ledger · freeware loan software · multi-currency lending · OpenCV webcam capture · digital signature lending · lending pro

</details>
