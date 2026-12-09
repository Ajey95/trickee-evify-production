# Finance transparency and servicing attention - 9 December 2026

The website supports human review. It is not an autonomous credit-underwriting, collection or regulatory classification system. This note records product research and design decisions; it does not certify regulatory compliance or establish which rules apply to a particular lender.

## Research and product implications

| Source | Finding used | Website decision |
| --- | --- | --- |
| [RBI KFS for Loans and Advances, 15 April 2024](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12663&Mode=) | Standardised, understandable loan facts and costs reduce information asymmetry. | Keep the source statement/KFS reference, agreed instalment and exact date visible. Do not invent APR, principal/interest breakdown, fees, loan terms or amortisation where records are absent. |
| [RBI Digital Lending Directions, 2025](https://www.rbi.org.in/scripts/BS_ViewMasDirections.aspx?id=12848) | Borrower disclosures, data use/consent, servicing and grievance handling matter in regulated digital lending. | Restrict each company to its authorised records; retain revisions and evidence. Private household goals, rewards and wallet balances do not become lender data. Lender/borrower-facing contractual disclosures and grievance operations need the appropriate lender setup. |
| [RBI recovery-agent responsibilities, 12 August 2022](https://www.rbi.org.in/Scripts/FS_Notification.aspx?Id=12378) | Recovery practices must respect privacy and avoid harassment or misleading representations. | Suggestions prompt verification and human support review. No borrower calls, messages, collection escalation or vehicle restrictions are automatically triggered. Team digests are distinct from borrower communication. |
| [NIST four principles of explainable AI](https://www.nist.gov/publications/four-principles-explainable-artificial-intelligence) | Explanations should be meaningful, faithful to the actual process, supported by evidence and explicit about knowledge limits. | Display actual inputs, arithmetic, rule/date basis, source age, revision and limitations. An attractive narrative is not a substitute for the calculation. |
| [CGAP consumer protection in digital credit](https://www.cgap.org/research/publication/consumer-protection-in-digital-credit) | Communication and consumer protection deserve deliberate design and testing. | Present clear, respectful next steps and assistance-review options. External research results are not converted into promised repayment improvements for this fleet. |

## Implemented servicing workflow

1. A full administrator previews a complete lender statement CSV for one company. Source time, reference and revision note are mandatory. Other-company asset IDs, duplicate instalments, malformed dates, non-finite/invalid amounts and incomplete reconciled rows are rejected.
2. Import appends an immutable statement in the existing finance import ledger. Expected revision and a deterministic parent slot prevent silent concurrent overwrites. Corrections retain the old interpretation; omitted accounts become unknown, never automatically paid.
3. The start screen shows recorded overdue instalments, today's due dates, verification cases and the next seven calendar days before OEM graphs. The same items feed the bell and the full attention page.
4. A row explains: scheduled amount and due date; source payment state and amount; `max(0, scheduled - reconciled paid)`; the company's timezone and payment snapshot date; and the exact reason for attention. Amounts in different currencies are never summed together.
5. Pending/disputed payments withhold a balance conclusion. Overpayments require allocation review. Statements more than one reporting day old require verification before action. Days past due are labelled with the date through which payments are known.
6. The row shows owner and follow-up deadline when supplied, with a suggested human next action. This is not a default probability, an accusation about a person, an SMA/NPA classification, or a decision to deny credit.
7. CSV reports preserve the source, formula, rule/revision and evidence basis. Excel formula-leading text is escaped. A separate versioned input CSV preserves exact identifiers on reimport, including original apostrophes. The physical CSV record limit includes blank template scaffolding, preventing silent truncation. Report access is rechecked before release.

## Boundaries and acceptance

- The actual 20-vehicle OEM import contains no documented repayment schedule or reconciled lender payments. Its financial status remains **not established** until a statement is imported.
- Three payment examples live only in the existing isolated programme company, with an explicit declared-scenario label. They are not actual borrower history and are not merged into the provider portfolio.
- Historical replay respects when a statement entered the ledger. An exit control restores current review time. Current safety holds remain separate.
- Loan terms, legal payment cut-offs, grace periods, holidays, rescheduling approvals, fees and applicable regulatory classifications require authoritative lender records and lender review. No new charges are calculated here.
- Automatic emails go only to opted-in, currently approved finance members. No borrower reminders or third-party recovery messages are sent by this feature.
- Mobile builds and emulator work stopped at the user's request. Website local verification is complete; evidence and remaining activation gates are in `2026-12-09-website-handover.md`.
