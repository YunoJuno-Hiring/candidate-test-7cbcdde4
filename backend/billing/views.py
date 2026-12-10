from django.db.models import QuerySet
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Invoice
from .serializers import (
    InvoiceDetailSerializer,
    InvoiceSerializer,
    MonthQuerySerializer,
    RunBillingSerializer,
)
from .services import run_billing


# Could be a manager method but overkill for a single use case.
def _invoices_for(user) -> QuerySet[Invoice]:
    """Company admins see their company's invoices, freelancers their own."""
    invoices = Invoice.objects.select_related('company', 'freelancer')
    if hasattr(user, 'company_admin'):
        return invoices.filter(company=user.company_admin.company)
    if hasattr(user, 'freelancer'):
        return invoices.filter(freelancer=user.freelancer)
    return Invoice.objects.none()


class BillingRunView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        if not hasattr(request.user, 'company_admin'):
            return Response(
                {'detail': 'Only company admins can run billing.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = RunBillingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run = run_billing(
            request.user.company_admin.company,
            serializer.validated_data['month'],
            request.user,
        )
        return Response({
            'run_id': run.id,
            'invoices_generated': run.invoices_generated,
            'status': 'completed',
        })


class InvoiceListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        query = MonthQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        invoices = _invoices_for(request.user).filter(month=query.validated_data['month'])
        return Response(InvoiceSerializer(invoices, many=True).data)


class InvoiceDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        try:
            invoice = _invoices_for(request.user).prefetch_related('line_items').get(pk=pk)
        except Invoice.DoesNotExist:
            return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
        return Response(InvoiceDetailSerializer(invoice).data)
