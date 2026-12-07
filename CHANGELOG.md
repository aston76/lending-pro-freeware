# Changelog

Pour une présentation complète en français de toutes les nouveautés, consulter [`NOUVEAUTES.md`](NOUVEAUTES.md).

## 1.7.0 - 2026-12-07

- Binary release for macOS only (Apple Silicon, macOS 15 or later; not notarized). Windows stays on 1.6.0.
- Translated the entire interface into French, Spanish, German, Portuguese (Brazil), Filipino and Chinese (Simplified), alongside English; the language switches live from Settings and dates and amounts follow the selected locale.
- Extended the currency list from 22 to 54, with 0-decimal (JPY, KRW, VND, IDR, CLP, HUF, TWD, XOF, XAF) and 3-decimal (KWD, BHD, OMR, JOD) formatting kept in sync between Python and JavaScript.
- New Lending Pro logo (eight-segment repayment ring around the L) for the app, macOS and Windows icons, the GitHub banner and the in-app brand mark; Penpot redesign boards added under `docs/redesign/`.
- Fixed SMS sending crashing on an invalid phone number (missing `re` import).
- Fixed refinance cash given to the client when the rollover exceeds the new principal, and the dashboard "total disbursed" figure for refinanced loans.
- Payments are now rounded to cents before saving, and a loan is marked paid when the cent-rounded totals match.
- Fixed date handling that used UTC instead of the local date (the calendar could skip the last day of the month).
- Fixed quick actions breaking for client names containing an apostrophe.

## 1.6.0 - 2026-12-07

- Added fully local front/back OCR when creating a client, with no cloud upload or telemetry.
- Replaced the general document-camera action with native physical-scanner acquisition (macOS Image Capture, Windows WIA), automatic client naming, local storage and consistency analysis.
- Added physical-scanner input to the identity workflow for passport biometric/MRZ pages and other official identity documents.
- Added an explicit camera guide and instructions for passport biometric/MRZ pages while preserving card capture and automatic perspective correction.
- Added reviewable autofill for names, document type and number, birth date, expiry, nationality, gender and address.
- Added validated MRZ parsing for international passports, visas and machine-readable identity cards.
- Added named front/back identity-image storage in the client document vault, with the existing open, rename and delete controls.
- Added Philippine document detection for PhilID/PhilSys, driver's licenses, UMID, SSS and PRC identity cards.
- Added automatic 0°/90°/180°/270° orientation selection, card-edge crop, perspective correction, local contrast and gentle sharpening.
- Hardened 180° orientation selection so RapidOCR's per-line correction cannot leave the saved document upside down, and made QR codes supporting rather than decisive front/back evidence.
- Added best-effort front/back detection and automatic reordering when both sides were scanned in reverse.
- Removed an unused intermediate PNG encoding and kept the lazy-loaded OCR models warm between scans, releasing them during coordinated application shutdown.
- Prevented Python bytecode caches from being written inside the macOS app so its ad hoc signature remains valid after launch.
- Added customer media to local and Google Drive backup sets and restored portable media paths with the database.
- Hardened OCR/MRZ validation, low-confidence orientation handling and HTML escaping for recognized identity values.
- Automatically names a scanned identity document with its detected type plus the client's recognized first and last name, while preserving manual edits.
- Reuses the same OCR, image correction, automatic naming and profile-field review when an identity document is added later from an existing client profile.
- Added fully local consistency analysis for selected PDF and image documents, including scanned multi-page PDFs, source-page evidence and persisted review reports.
- Added explicit cross-document checks for names, identity numbers, birth dates, addresses, employers, expiry dates and comparable income amounts without inferring deception.
- Runs the consistency report automatically after an identity scan or supported PDF/image upload, with an incremental cache so only new documents are read again.
- Added a dynamic 0–100 documentary-reliability score that increases with objective evidence/corroboration and decreases for explicit inconsistencies, without making an automatic credit decision.
- Added a short, prioritized next-evidence checklist explaining what to request from the client when documentary reliability is low or inconsistent.
- Added guarded decision-path guidance for standard review, conditional review, more-information, identity hold and manual-exception cases; it never applies approval or loan terms automatically.
- Added multilingual generic field/position fallback plus dedicated Philippine ACR I-Card and Swiss identity, residence and driving-document recognition.
- Added macOS camera preflight, autofocus request, red/green document quality framing, stable automatic burst capture and best-frame selection.
- Added local portrait extraction from the confirmed identity front; it creates a 4:5 client profile photo only when no profile photo already exists.
- Replaced the legacy Haar portrait detector with OpenCV 5 FaceDetectorYN and the official 230 KB YuNet model for more reliable small printed faces.

## 1.5.1 - 2026-08-13

- Replaced the regional demo geography with fictitious Metro Manila data so public examples do not reveal the maintainer's real area.
- Replaced the personal contact address and local filesystem paths with public project support links and portable paths.
- Completed demo resets with the same guarantor, collateral, collector, fee and risk data as a first demo load.
- Included collectors, guarantors and collateral in the raw JSON backup so every documented business table is preserved.
- Removed the last regional vehicle plates and collateral locality from the public demo generator.
- Upgraded the transitive Nano ID dependency to a patched release and restored a clean npm security audit.
- Strengthened the privacy regression test without embedding former maintainer contact details in the public test source.
- Kept every mobile toolbar action inside the 390 px viewport while preserving menu, calculator and quick-create access.
- Restored the hidden state for custom buttons, sidebar actions and the login form so unavailable controls no longer appear active.
- Made the client directory readable at phone widths by retaining the primary ID, name and contact fields without horizontal clipping.

## 1.5.0 - 2026-07-27

- Added the official Lending Pro marketing banner and a GitHub-compatible animated product tour covering the dashboard, loans, payments, and client profile.
- Added full-resolution screenshots for the login screen, dashboard, collections, loans, payments, client details, settings, and donation reminder.
- Reworked the README and screenshot gallery with product positioning, feature coverage, installation, privacy, international support, and reproducible banner/GIF generation scripts.
- Replaced the legacy currency-symbol icon with a new international Lending Pro brand mark combining a financial ledger, portfolio growth and protection.
- Added matching macOS ICNS, Windows ICO and in-app PNG assets generated from one versioned brand source.
- Added an optional per-profile login screen shown before any business data is loaded.
- Added backend session locking so public business API calls remain unavailable until the active profile is authenticated.
- Added PBKDF2 password verification, legacy-hash upgrade support, five-attempt cooldown and manual session locking.
- Added independent settings for profile-password protection and login at startup; existing installations continue directly to the app by default.
- Fixed the Help & Guide module initialization order so its currency-aware content loads without a frontend error.
- Added a cross-platform test launcher that automatically uses the local project virtual environment when available.

## 1.4.0 - 2026-07-27

- Added guarantors/co-makers with contact details, identity data and local signatures.
- Added structured collateral records with valuation, identifiers and pledged/released/seized/sold lifecycle states.
- Added extended borrower KYC: identity number, date of birth, employer, occupation and gender.
- Added daily, weekly, biweekly and monthly repayment schedules while preserving legacy monthly loans.
- Added processing and insurance fees, net disbursement, upfront-interest handling and dated effective APR calculation.
- Added configurable, capped and idempotent automatic late penalties after a grace period.
- Added PAR 1/30/60/90, aging buckets, portfolio yield and post-default recovery reporting.
- Added collector management, loan assignment and performance reporting.
- Extended contracts and Excel exports with the new lending, guarantor, collateral and collector data.
- Added an About page with public project support links and made the visible application language consistently English.

## 1.3.2 - 2026-07-26

- Made the light interface the default for new installations.
- Preserved dark mode as an explicit user preference.
- Rebuilt all public screenshots in light mode with isolated fictitious data.
- Added a dedicated Markdown screenshot gallery with full-resolution links.

## 1.3.1 - 2026-07-26

- Changed the donation reminder to appear at most once every 7 days.
- Changed the reminder interval to 90 days after local donation confirmation.
- Removed the unused installation ID and future license-verification design.
- Localized the new reminder and confirmation labels in all 17 supported donation-dialog languages.

## 1.3.0 - 2026-07-26

- Added a checksum-verified command-line installer for Apple Silicon macOS.
- Added clean screenshots generated from an isolated empty/demo profile.
- Added 22 selectable currencies shared by the interface, SMS, PDF, and Excel exports.
- Removed the Philippines-only address search restriction and the fixed +63 company phone prefix.
- Added a persistent anonymous installation ID for future Ko-fi webhook matching.
- Removed the manual donation-reminder bypass; the reminder returns on every launch until verified.
- Added an offline language selector with 17 localized donation-dialog languages.
- Added official-build integrity rules for contributors and coding agents.

## 1.2.0 - 2026-07-26

- Renamed the public application to Lending Pro Freeware.
- Added a permanent dashboard donation action and an optional daily support reminder.
- Kept donation acknowledgement local and explicit; no payment status is inferred.
- Added public project, contribution, security, and licensing documentation.
- Strengthened exclusions for databases, credentials, keys, backups, and build artifacts.

## 1.1.0

- Added opt-in, isolated demo mode with an empty personal database by default.
- Improved loan, payment, penalty, export, backup, and shutdown workflows.
- Added a drag-to-Applications Apple Silicon DMG package.
