import datetime
import logging
from collections import defaultdict
from decimal import Decimal

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import QuerySet

from accounts.models import Company, Freelancer
from contracts.models import TimesheetEntry
from .models import BillingRun, Invoice, InvoiceLineItem

logger = logging.getLogger(__name__)

UNREVIEWED_STATUSES = {TimesheetEntry.STATUS_DRAFT, TimesheetEntry.STATUS_SUBMITTED}


# Ideally this would be a managers.py method for the TimeSheetEntry model for repeatability, but
# keeping scope within the billing app
def entries_for_month(company: Company, month: datetime.date) -> QuerySet[TimesheetEntry]:
    """The company's timesheet entries dated in the month that starts on `month`."""
    return TimesheetEntry.objects.filter(
        contract__company=company,
        date__year=month.year,
        date__month=month.month,
    ).select_related('contract__freelancer__user')


def line_amount(entry: TimesheetEntry) -> Decimal:
    """The price of one entry: a full day at the contract's rate, whatever the hours."""
    return entry.contract.daily_rate


def issue_invoice(
    run: BillingRun, freelancer: Freelancer, entries: list[TimesheetEntry]
) -> Invoice:
    """Create an invoice with one line per entry. Every invoice is made here.

    Call it inside a transaction, so an invoice never exists without its lines.
    """
    invoice = Invoice.objects.create(
        company=run.company,
        freelancer=freelancer,
        billing_run=run,
        month=run.month,
        total_amount=sum(line_amount(entry) for entry in entries),
    )
    InvoiceLineItem.objects.bulk_create(
        InvoiceLineItem(
            invoice=invoice,
            timesheet_entry=entry,
            date=entry.date,
            hours=entry.hours,
            daily_rate=entry.contract.daily_rate,
            amount=line_amount(entry),
        )
        for entry in entries
    )
    return invoice


@transaction.atomic
def run_billing(company: Company, month: datetime.date, user: User) -> BillingRun:
    """Invoice each freelancer whose hours for the month are all reviewed.

    A freelancer with draft or submitted entries is held until a later run.
    A freelancer already invoiced for the month gets nothing new.
    """
    # A second run for the same company waits here, then finds the work done.
    Company.objects.select_for_update().get(pk=company.pk)
    run = BillingRun.objects.create(company=company, month=month, created_by=user)
    invoiced = set(
        Invoice.objects.filter(company=company, month=month)
        .values_list('freelancer_id', flat=True)
    )

    unbilled_by_freelancer = defaultdict(list)
    for entry in entries_for_month(company, month).filter(invoice_line__isnull=True):
        unbilled_by_freelancer[entry.contract.freelancer].append(entry)

    for freelancer, entries in unbilled_by_freelancer.items():
        approved = [e for e in entries if e.status == TimesheetEntry.STATUS_APPROVED]
        if freelancer.id in invoiced:
            if approved:
                logger.warning(
                    'Approved entries after invoicing not billed: freelancer_id=%s '
                    'company_id=%s month=%s count=%s',
                    freelancer.id, company.id, f'{month:%Y-%m}', len(approved),
                )
            continue
        if any(e.status in UNREVIEWED_STATUSES for e in entries):
            logger.info(
                'Freelancer held, unreviewed hours: freelancer_id=%s company_id=%s month=%s',
                freelancer.id, company.id, f'{month:%Y-%m}',
            )
            continue
        if approved:
            issue_invoice(run, freelancer, approved)
            run.invoices_generated += 1

    run.save(update_fields=['invoices_generated'])
    return run
