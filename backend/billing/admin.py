from django.contrib import admin

from .models import Invoice, InvoiceLineItem


class ReadOnlyAdminMixin:
    """Issued invoices are never changed: a correction means voiding and reissuing."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class InvoiceLineItemInline(ReadOnlyAdminMixin, admin.TabularInline):
    model = InvoiceLineItem
    fields = ['date', 'hours', 'daily_rate', 'amount', 'timesheet_entry']


@admin.register(Invoice)
class InvoiceAdmin(ReadOnlyAdminMixin, admin.ModelAdmin):
    list_display = [
        'id', 'company', 'freelancer', 'month', 'total_amount', 'emailed_at', 'email_attempts',
    ]
    list_filter = [('emailed_at', admin.EmptyFieldListFilter), 'month', 'company']
    search_fields = ['id']
    list_select_related = ['company', 'freelancer']
    inlines = [InvoiceLineItemInline]
