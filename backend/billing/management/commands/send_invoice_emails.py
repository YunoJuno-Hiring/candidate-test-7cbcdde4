from django.core.management.base import BaseCommand

from billing.emails import send_unsent_invoice_emails


class Command(BaseCommand):
    help = 'Email every unsent invoice. Failed ones are tried again on the next run.'

    def handle(self, *args, **options):
        sent, failed = send_unsent_invoice_emails()
        self.stdout.write(f'Sent {sent}, failed {failed}.')
