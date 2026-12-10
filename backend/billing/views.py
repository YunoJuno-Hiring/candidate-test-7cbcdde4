from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import RunBillingSerializer
from .services import run_billing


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


# --- Stub endpoints ---
# These exist so the wired billing UI behaves correctly.


class InvoiceListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response([])


class InvoiceDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        return Response({'detail': 'Not found.'}, status=status.HTTP_404_NOT_FOUND)
