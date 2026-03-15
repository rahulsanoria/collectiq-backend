from rest_framework import serializers
from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = '__all__'


class CustomerListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for list views"""
    class Meta:
        model = Customer
        fields = [
            'id', 'name', 'phone', 'city', 'state',
            'credit_score', 'risk_level', 'propensity_score',
            'preferred_language', 'best_call_window'
        ]


class CustomerDetailSerializer(serializers.ModelSerializer):
    """Full serializer with loan count"""
    total_loans     = serializers.SerializerMethodField()
    active_cases    = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = '__all__'

    def get_total_loans(self, obj):
        return obj.loans.count()

    def get_active_cases(self, obj):
        return obj.cases.filter(status__in=['open', 'in_progress']).count()