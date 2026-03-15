from rest_framework import generics, filters
from .models import Loan
from .serializers import LoanSerializer, LoanDetailSerializer


class LoanListView(generics.ListAPIView):
    """
    GET /api/loans/              — list all loans
    GET /api/loans/?status=overdue — filter overdue
    """
    serializer_class = LoanSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['loan_number', 'customer__name', 'customer__phone']
    ordering_fields = ['days_overdue', 'outstanding', 'created_at']
    ordering = ['-days_overdue']

    def get_queryset(self):
        queryset = Loan.objects.select_related('customer').all()
        status_filter = self.request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        return queryset


class LoanDetailView(generics.RetrieveAPIView):
    """
    GET /api/loans/<id>/         — full loan detail with payments
    """
    queryset = Loan.objects.select_related('customer').prefetch_related('payments')
    serializer_class = LoanDetailSerializer
    