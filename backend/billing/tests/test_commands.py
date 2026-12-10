import datetime
import smtplib
from decimal import Decimal

import pytest
from django.core import mail
from django.core.management import call_command

from billing.models import Invoice
from billing.services import run_billing
from contracts.models import TimesheetEntry

APRIL = datetime.date(2026, 4, 1)


@pytest.fixture
def invoice(northstar, admin_user, active_contract):
    TimesheetEntry.objects.create(
        contract=active_contract,
        date=datetime.date(2026, 4, 1),
        hours=Decimal('8.0'),
        status='approved',
    )
    run_billing(northstar, APRIL, admin_user)
    return Invoice.objects.get()


@pytest.mark.django_db
def test_sends_each_unsent_invoice_once(invoice):
    call_command('send_invoice_emails')

    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ['billing@northstar.test', 'freelancer@test.test']
    invoice.refresh_from_db()
    assert invoice.emailed_at is not None

    call_command('send_invoice_emails')

    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_failed_send_keeps_invoice_and_retries_next_run(invoice, mocker):
    mocker.patch(
        'django.core.mail.EmailMessage.send', side_effect=smtplib.SMTPException('Server down')
    )

    call_command('send_invoice_emails')

    invoice.refresh_from_db()
    assert invoice.emailed_at is None
    assert invoice.email_attempts == 1
    assert invoice.email_error == 'Server down'

    mocker.stopall()
    call_command('send_invoice_emails')

    invoice.refresh_from_db()
    assert len(mail.outbox) == 1
    assert invoice.emailed_at is not None
    assert invoice.email_error == ''
