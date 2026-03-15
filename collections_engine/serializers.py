from rest_framework import serializers
from .models import CollectionCase, CallLog, CommunicationLog
from customers.serializers import CustomerListSerializer
from loans.serializers import LoanSerializer


class CallLogSerializer(serializers.ModelSerializer):
    agent_name = serializers.CharField(source='agent.get_full_name', read_only=True)

    class Meta:
        model = CallLog
        fields = '__all__'


class CommunicationLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommunicationLog
        fields = '__all__'


class CollectionCaseSerializer(serializers.ModelSerializer):
    customer    = CustomerListSerializer(read_only=True)
    loan        = LoanSerializer(read_only=True)
    calls       = CallLogSerializer(many=True, read_only=True)
    total_calls = serializers.SerializerMethodField()
    last_outcome = serializers.SerializerMethodField()

    class Meta:
        model = CollectionCase
        fields = '__all__'

    def get_total_calls(self, obj):
        return obj.calls.count()

    def get_last_outcome(self, obj):
        last = obj.calls.order_by('-called_at').first()
        return last.outcome if last else None


class CollectionCaseListSerializer(serializers.ModelSerializer):
    """Lightweight for list views"""
    customer_name   = serializers.CharField(source='customer.name', read_only=True)
    customer_phone  = serializers.CharField(source='customer.phone', read_only=True)
    loan_number     = serializers.CharField(source='loan.loan_number', read_only=True)
    emi_amount      = serializers.DecimalField(source='loan.emi_amount', max_digits=10, decimal_places=2, read_only=True)
    total_calls     = serializers.SerializerMethodField()
    last_outcome    = serializers.SerializerMethodField()

    class Meta:
        model = CollectionCase
        fields = [
            'id', 'case_number', 'customer_name', 'customer_phone',
            'loan_number', 'emi_amount', 'days_overdue', 'overdue_amount',
            'status', 'ai_priority_score', 'ai_best_time',
            'total_calls', 'last_outcome', 'created_at'
        ]

    def get_total_calls(self, obj):
        return obj.calls.count()

    def get_last_outcome(self, obj):
        last = obj.calls.order_by('-called_at').first()
        return last.outcome if last else None