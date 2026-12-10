import datetime
import re

from django.utils import timezone
from rest_framework import serializers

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
