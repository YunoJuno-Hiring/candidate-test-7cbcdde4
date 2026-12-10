import datetime
import logging
from decimal import Decimal

import pytest
from django.core import mail

from billing.models import Invoice, InvoiceLineItem
from billing.services import run_billing
from contracts.models import Contract, TimesheetEntry

APRIL = datetime.date(2026, 4, 1)


def add_entry(contract, day, status, month=4, hours='8.0'):
    return TimesheetEntry.objects.create(
        contract=contract,
        date=datetime.date(2026, month, day),
        hours=Decimal(hours),
        status=status,
    )


@pytest.mark.django_db
def test_run_bills_approved_entries_one_invoice_per_freelancer(
    northstar, admin_user, active_contract
):
    second_contract = Contract.objects.create(
        company=northstar,
        freelancer=active_contract.freelancer,
        daily_rate=Decimal('400.00'),
        start_date=datetime.date(2026, 1, 1),
        end_date=datetime.date(2026, 12, 31),
        status='active',
    )
    add_entry(active_contract, 1, 'approved', hours='4.0')
    add_entry(active_contract, 2, 'approved')
    add_entry(second_contract, 3, 'approved')
    add_entry(active_contract, 6, 'rejected')
    add_entry(active_contract, 4, 'approved', month=5)

    run = run_billing(northstar, APRIL, admin_user)

    invoice = Invoice.objects.get()
    assert run.invoices_generated == 1
    assert invoice.freelancer == active_contract.freelancer
    assert invoice.company == northstar
    assert invoice.month == APRIL
    lines = list(invoice.line_items.order_by('date'))
    assert [line.date.day for line in lines] == [1, 2, 3]
    assert [line.amount for line in lines] == [
        Decimal('600.00'), Decimal('600.00'), Decimal('400.00'),
    ]
    assert invoice.total_amount == Decimal('1600.00')


@pytest.mark.django_db
def test_freelancer_with_unreviewed_hours_is_held_then_billed(
    northstar, admin_user, active_contract, submitted_entry
):
    add_entry(active_contract, 1, 'approved')

    held_run = run_billing(northstar, APRIL, admin_user)

    assert held_run.invoices_generated == 0
    assert not Invoice.objects.exists()

    submitted_entry.status = 'approved'
    submitted_entry.save()
    run_billing(northstar, APRIL, admin_user)

    invoice = Invoice.objects.get()
    assert invoice.line_items.count() == 2
    assert invoice.total_amount == Decimal('1200.00')


@pytest.mark.django_db
def test_rerun_bills_nothing_new_for_invoiced_freelancer(
    northstar, admin_user, active_contract, caplog
):
    add_entry(active_contract, 1, 'approved')
    run_billing(northstar, APRIL, admin_user)
    add_entry(active_contract, 2, 'approved')

    with caplog.at_level(logging.WARNING, logger='billing.services'):
        rerun = run_billing(northstar, APRIL, admin_user)

    assert rerun.invoices_generated == 0
    assert Invoice.objects.count() == 1
    assert InvoiceLineItem.objects.count() == 1
    assert any(record.levelno == logging.WARNING for record in caplog.records)


@pytest.mark.django_db
def test_run_sends_no_email(northstar, admin_user, active_contract):
    add_entry(active_contract, 1, 'approved')

    run_billing(northstar, APRIL, admin_user)

    assert mail.outbox == []
    assert Invoice.objects.get().emailed_at is None
