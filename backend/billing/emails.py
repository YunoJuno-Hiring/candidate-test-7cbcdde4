import logging

from django.core.mail import EmailMessage
from django.db import transaction
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Invoice

logger = logging.getLogger(__name__)


def build_invoice_email(invoice: Invoice) -> EmailMessage:
    """One plain-text email to both the company and the freelancer.

    Raises ValueError when neither has an address, so the sender records it as a failure.
    """
    recipients = list(filter(None, [invoice.company.billing_email, invoice.freelancer.user.email]))
    if not recipients:
        raise ValueError('No recipient address')
    return EmailMessage(
        subject=(
            f'Invoice for {invoice.month:%B %Y} — {invoice.company.name} — '
            f'{invoice.freelancer.name}'
        ),
        body=render_to_string('billing/invoice_email.txt', {'invoice': invoice}),
        to=recipients,
    )


def send_unsent_invoice_emails() -> tuple[int, int]:
    """Email each unsent invoice once, and return how many were sent and how many failed.

    A failed invoice stays unsent and is tried again on the next call.
    """
    unsent_ids = list(Invoice.objects.filter(emailed_at__isnull=True).values_list('id', flat=True))
    sent = 0
    failures = {}
    for invoice_id in unsent_ids:
        with transaction.atomic():
            # Skip an invoice another sender holds, so two senders never email it twice.
            invoice = (
                Invoice.objects.select_for_update(skip_locked=True, of=('self',))
                .select_related('company', 'freelancer__user')
                .filter(pk=invoice_id, emailed_at__isnull=True)
                .first()
            )
            if invoice is None:
                continue
            try:
                build_invoice_email(invoice).send()
            except (OSError, ValueError) as exc:
                # OSError covers SMTP and connection errors; ValueError covers bad headers.
                invoice.email_attempts += 1
                invoice.email_error = failures[invoice.id] = str(exc)
            else:
                invoice.emailed_at = timezone.now()
                invoice.email_error = ''
                sent += 1
            invoice.save(update_fields=['emailed_at', 'email_attempts', 'email_error'])

    if failures:
        logger.warning(
            '%s invoice emails failed: %s; last error: %s',
            len(failures), ', '.join(failures), list(failures.values())[-1],
        )
    return sent, len(failures)
