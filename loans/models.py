from django.db import models
from customers.models import Customer


class Loan(models.Model):
    """Loan account details"""

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('overdue', 'Overdue'),
        ('closed', 'Closed'),
        ('npa', 'NPA'),
        ('restructured', 'Restructured'),
    ]

    VEHICLE_TYPES = [
        ('motorcycle', 'Motorcycle'),
        ('scooter', 'Scooter'),
        ('electric', 'Electric Vehicle'),
        ('moped', 'Moped'),
    ]

    # Relationships
    customer        = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='loans')

    # Loan Details
    loan_number     = models.CharField(max_length=50, unique=True)
    vehicle_type    = models.CharField(max_length=20, choices=VEHICLE_TYPES)
    principal       = models.DecimalField(max_digits=10, decimal_places=2)
    interest_rate   = models.DecimalField(max_digits=5, decimal_places=2)
    tenure_months   = models.IntegerField()
    emi_amount      = models.DecimalField(max_digits=10, decimal_places=2)
    outstanding     = models.DecimalField(max_digits=10, decimal_places=2)

    # Status
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    disbursement_date   = models.DateField()
    next_emi_date       = models.DateField()
    days_overdue        = models.IntegerField(default=0)
    emis_paid           = models.IntegerField(default=0)
    emis_remaining      = models.IntegerField(default=0)
    missed_emis         = models.IntegerField(default=0)

    # Timestamps
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'loans'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.loan_number} - {self.customer.name}"


class Payment(models.Model):
    """Payment history for each loan"""

    STATUS_CHOICES = [
        ('paid', 'Paid'),
        ('missed', 'Missed'),
        ('partial', 'Partial'),
        ('waived', 'Waived'),
    ]

    loan            = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name='payments')
    due_date        = models.DateField()
    paid_date       = models.DateField(blank=True, null=True)
    due_amount      = models.DecimalField(max_digits=10, decimal_places=2)
    paid_amount     = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES)
    late_fee        = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'payments'
        ordering = ['-due_date']

    def __str__(self):
        return f"{self.loan.loan_number} - {self.due_date} - {self.status}"
