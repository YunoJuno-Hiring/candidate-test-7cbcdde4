import datetime
from decimal import Decimal

import pytest
from django.contrib.auth.models import User

from billing.models import Invoice
from billing.services import run_billing
from contracts.models import TimesheetEntry

APRIL = datetime.date(2026, 4, 1)


@pytest.mark.django_db
def test_superuser_cannot_change_invoice_in_admin(client, admin_user, active_contract):
    TimesheetEntry.objects.create(
        contract=active_contract, date=APRIL, hours='8.0', status='approved'
    )
    run_billing(active_contract.company, APRIL, admin_user)
    invoice = Invoice.objects.get()
    client.force_login(User.objects.create_superuser('root', 'root@test.test', 'pass'))

    resp = client.post(
        f'/admin/billing/invoice/{invoice.id}/change/',
        {'month': '2026-04-01', 'total_amount': '1.00', 'email_attempts': '0'},
    )

    assert resp.status_code == 403
    invoice.refresh_from_db()
    assert invoice.total_amount == Decimal('600.00')
