import datetime

import pytest
from django.utils import timezone

from billing.models import BillingRun, Invoice
from contracts.models import TimesheetEntry


def current_month():
    return timezone.localdate().replace(day=1)


def next_month():
    return (current_month() + datetime.timedelta(days=32)).replace(day=1)


@pytest.mark.django_db
def test_admin_runs_billing_and_gets_run_id(admin_client, northstar, active_contract):
    TimesheetEntry.objects.create(
        contract=active_contract, date=datetime.date(2026, 4, 1), hours='8.0', status='approved'
    )

    resp = admin_client.post('/api/billing/runs/', {'month': '2026-04'}, format='json')

    assert resp.status_code == 200
    run = BillingRun.objects.get()
    assert resp.json() == {'run_id': run.id, 'invoices_generated': 1, 'status': 'completed'}
    assert run.company == northstar
    assert Invoice.objects.get().billing_run == run


@pytest.mark.django_db
def test_freelancer_cannot_run_billing(freelancer_client):
    resp = freelancer_client.post('/api/billing/runs/', {'month': '2026-04'}, format='json')

    assert resp.status_code == 403
    assert resp.json() == {'detail': 'Only company admins can run billing.'}
    assert not BillingRun.objects.exists()


@pytest.mark.django_db
@pytest.mark.parametrize('month', [
    '2026-13',
    'May',
    f'{current_month():%Y-%m}',
    f'{next_month():%Y-%m}',
], ids=['bad-month-number', 'not-a-date', 'current-month', 'next-month'])
def test_run_rejects_bad_month(admin_client, month):
    resp = admin_client.post('/api/billing/runs/', {'month': month}, format='json')

    assert resp.status_code == 400
    assert list(resp.json()) == ['month']
    assert not BillingRun.objects.exists()
