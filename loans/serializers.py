from rest_framework import serializers
from .models import Loan, Payment
from customers.serializers import CustomerListSerializer


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = '__all__'


class LoanSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source='customer.name', read_only=True)

    class Meta:
        model = Loan
        fields = '__all__'


class LoanDetailSerializer(serializers.ModelSerializer):
    customer    = CustomerListSerializer(read_only=True)
    payments    = PaymentSerializer(many=True, read_only=True)
    payment_rate = serializers.SerializerMethodField()

    class Meta:
        model = Loan
        fields = '__all__'

    def get_payment_rate(self, obj):
        total = obj.payments.count()
        if total == 0:
            return 0
        paid = obj.payments.filter(status='paid').count()
        return round(paid / total * 100, 1)