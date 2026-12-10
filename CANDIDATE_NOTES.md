# Candidate notes

## What you built and why

Task B, the monthly billing run, seemed the best fit given the role is backend leaning. Task C also links to some work I've done recently, so it would have been a nice exercise in comparing approaches. But billing is where the data model and the failure cases matter most: money, idempotency, and an email that can fail after the invoice is saved. It also sits between the other two, since Task A's approvals feed it and Task C would announce what it issues, which made "how would this fit in the wider product?" a natural question for the design.

## Key implementation notes

- **Model.** An `Invoice` per company × freelancer × month, with a line per approved entry. Each line copies the entry's hours and the contract's rate, so later edits do not change an issued invoice.
- **Idempotency.** Database constraints allow one invoice per company, freelancer and month, and one line per entry, so running a month again bills nothing new. A run locks the company row, so a second run waits.
- **Who gets billed.** I chose to hold a freelancer with draft or submitted hours until a later run, since their month only gets one invoice. An entry approved after invoicing is logged, not billed.
- **Ended months only (UTC).** The Billing page defaults to the current month, so the first click shows its error banner. I left the frontend alone to keep this a backend task.
- **Transaction boundaries.** I kept email out of the request. A run saves its invoices in one transaction and sends nothing, so a mail outage can never undo an invoice. `send_invoice_emails` sends each unsent invoice in its own transaction and retries failures on its next run. Locally, run `task send-invoices` to see the emails in Mailpit.
- **Later work.** `line_amount()` is the one place an entry is priced: a full day at the daily rate. Task A totals hours × rate, so that is a product call to settle. `issue_invoice()` is the one place for Task C's `invoice.issued` event.

## Your workflow

I use several Claude Code agents for planning, building and checking, with my own setup: engineering tenets and a list of decisions I've already made on other projects (for example, never send email inside a web request).

After an initial read of the brief, I gave Claude my own requirements. It drafted them as numbered clauses, then questioned me in rounds, and I made every product and design call. The back-and-forth went both ways: I pushed back where it built too much too soon (sequential invoice numbers, an outbox table), and it pushed back where I was cutting the wrong thing, as dropping the send record would have left no answer to "what if the email fails after commit?".

A fresh session then built it milestone by milestone, one commit per feature, with tests written by a separate agent rather than the one that wrote the code. Finally I ran the manual test stories in a real browser and read the diff and these notes before pushing.

## Next steps

Given another four hours, I would look at:

- Voiding and reissuing, and supplementary invoices for late entries.
- Locking invoiced entries, and stopping freelancers approving their own (`contracts/views.py:143-164`).
- A retry cap, alerts on repeated failures, and a scheduler or queue worker to run the sender.
