from rest_framework import generics, filters
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.db.models import Avg
from .models import Customer
from .serializers import (
    CustomerSerializer,
    CustomerListSerializer,
    CustomerDetailSerializer
)


class CustomerListView(generics.ListCreateAPIView):
    """
    GET  /api/customers/         — list all customers
    POST /api/customers/         — create customer
    """
    queryset = Customer.objects.all()
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'phone', 'city']
    ordering_fields = ['propensity_score', 'credit_score', 'created_at']

    def get_serializer_class(self):
        if self.request.method == 'GET':
            return CustomerListSerializer
        return CustomerSerializer


class CustomerDetailView(generics.RetrieveUpdateAPIView):
    """
    GET   /api/customers/<id>/   — get customer detail
    PATCH /api/customers/<id>/   — update customer
    """
    queryset = Customer.objects.all()
    serializer_class = CustomerDetailSerializer


@api_view(['GET'])
def customer_stats(request):
    """
    GET /api/customers/stats/
    Dashboard stats for manager
    """
    stats = {
        'total_customers':  Customer.objects.count(),
        'high_risk':        Customer.objects.filter(risk_level='high').count(),
        'medium_risk':      Customer.objects.filter(risk_level='medium').count(),
        'low_risk':         Customer.objects.filter(risk_level='low').count(),
        'avg_credit_score': round(Customer.objects.aggregate(avg=Avg('credit_score'))['avg'] or 0, 1),
        'avg_propensity':   round(Customer.objects.aggregate(avg=Avg('propensity_score'))['avg'] or 0, 2),
    }
    return Response(stats)