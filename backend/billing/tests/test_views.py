import datetime

import pytest
from django.utils import timezone

from billing.models import BillingRun, Invoice
from billing.services import run_billing
from contracts.models import TimesheetEntry


APRIL = datetime.date(2026, 4, 1)
MAY = datetime.date(2026, 5, 1)


def bill(contract, month, user):
    TimesheetEntry.objects.create(
        contract=contract, date=month, hours='8.0', status='approved'
    )
    run_billing(contract.company, month, user)
    return Invoice.objects.get(company=contract.company, month=month)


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


@pytest.mark.django_db
def test_list_shows_only_own_company_for_month(
    admin_client, admin_user, active_contract, other_contract
):
    april = bill(active_contract, APRIL, admin_user)
    bill(active_contract, MAY, admin_user)
    bill(other_contract, APRIL, admin_user)

    resp = admin_client.get('/api/invoices/', {'month': '2026-04'})

    assert resp.status_code == 200
    assert [invoice['id'] for invoice in resp.json()] == [april.id]


@pytest.mark.django_db
def test_detail_hides_other_companys_invoice(admin_client, admin_user, other_contract):
    other = bill(other_contract, APRIL, admin_user)

    resp = admin_client.get(f'/api/invoices/{other.id}/')

    assert resp.status_code == 404
    assert resp.json() == {'detail': 'Not found.'}
