import datetime
import re

from django.utils import timezone
from rest_framework import serializers

from accounts.serializers import CompanySerializer, FreelancerSerializer
from .models import Invoice, InvoiceLineItem

MONTH_PATTERN = re.compile(r'\d{4}-\d{2}')


class MonthField(serializers.Field):
    """A month as `YYYY-MM`, held as the date of its first day."""

    default_error_messages = {'invalid': 'Enter a month as YYYY-MM.'}

    def to_internal_value(self, data):
        if not isinstance(data, str) or not MONTH_PATTERN.fullmatch(data):
            self.fail('invalid')
        try:
            return datetime.datetime.strptime(data, '%Y-%m').date()
        except ValueError:
            self.fail('invalid')

    def to_representation(self, value):
        return f'{value:%Y-%m}'


class RunBillingSerializer(serializers.Serializer):
    month = MonthField()

    def validate_month(self, value):
        if value >= timezone.localdate().replace(day=1):
            raise serializers.ValidationError('Only months that have ended can be billed.')
        return value


class MonthQuerySerializer(serializers.Serializer):
    month = MonthField()


class InvoiceLineItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLineItem
        fields = ['date', 'hours', 'daily_rate', 'amount']


class InvoiceSerializer(serializers.ModelSerializer):
    month = MonthField()
    company = CompanySerializer()
    freelancer = FreelancerSerializer()

    class Meta:
        model = Invoice
        fields = [
            'id', 'month', 'company', 'freelancer', 'total_amount', 'emailed_at', 'created_at',
        ]


class InvoiceDetailSerializer(InvoiceSerializer):
    line_items = InvoiceLineItemSerializer(many=True)

    class Meta(InvoiceSerializer.Meta):
        fields = InvoiceSerializer.Meta.fields + ['email_attempts', 'email_error', 'line_items']
