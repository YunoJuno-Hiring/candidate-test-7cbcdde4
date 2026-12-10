import secrets

from django.contrib.auth.models import User
from django.db import models

from accounts.models import Company, Freelancer
from contracts.models import TimesheetEntry


def _new_id():
    """A random id, so ids cannot be guessed or used to count invoices."""
    return secrets.token_hex(6)


class BillingRun(models.Model):
    """One click of "Run billing" by a company admin for one month."""

    id = models.CharField(max_length=12, primary_key=True, default=_new_id, editable=False)
    month = models.DateField(help_text='First day of the billed month.')
    invoices_generated = models.PositiveIntegerField(default=0)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name='billing_runs')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.company} {self.month:%Y-%m} run {self.id}'


class Invoice(models.Model):
    """One invoice per company, freelancer and month.

    `emailed_at` stays empty until the invoice email is sent; failed sends count up
    `email_attempts` and keep the last `email_error`.
    """

    id = models.CharField(max_length=12, primary_key=True, default=_new_id, editable=False)
    month = models.DateField(help_text='First day of the billed month.')
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    emailed_at = models.DateTimeField(null=True, blank=True)
    email_attempts = models.PositiveIntegerField(default=0)
    email_error = models.TextField(blank=True)
    company = models.ForeignKey(Company, on_delete=models.PROTECT, related_name='invoices')
    freelancer = models.ForeignKey(Freelancer, on_delete=models.PROTECT, related_name='invoices')
    billing_run = models.ForeignKey(BillingRun, on_delete=models.PROTECT, related_name='invoices')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'id']
        constraints = [
            models.UniqueConstraint(
                fields=['company', 'freelancer', 'month'], name='one_invoice_per_month'
            ),
        ]

    def __str__(self):
        return f'{self.id}: {self.freelancer} → {self.company}, {self.month:%Y-%m}'


class InvoiceLineItem(models.Model):
    """One approved timesheet entry on an invoice.

    Date, hours and rate are copied from the entry and contract, so later edits to them
    do not change an issued invoice. An entry can be on at most one line.
    """

    date = models.DateField()
    hours = models.DecimalField(max_digits=5, decimal_places=2)
    daily_rate = models.DecimalField(max_digits=8, decimal_places=2)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='line_items')
    timesheet_entry = models.OneToOneField(
        TimesheetEntry, on_delete=models.PROTECT, related_name='invoice_line'
    )

    class Meta:
        ordering = ['date']

    def __str__(self):
        return f'{self.invoice_id} {self.date}: {self.amount}'
