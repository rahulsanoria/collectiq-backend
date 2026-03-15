from django.db import models


class Customer(models.Model):
    """Core customer profile"""

    LANGUAGE_CHOICES = [
        ('hindi', 'Hindi'),
        ('english', 'English'),
        ('telugu', 'Telugu'),
        ('tamil', 'Tamil'),
        ('marathi', 'Marathi'),
        ('kannada', 'Kannada'),
        ('gujarati', 'Gujarati'),
        ('bengali', 'Bengali'),
    ]

    RISK_LEVELS = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
    ]

    # Basic Info
    name            = models.CharField(max_length=255)
    phone           = models.CharField(max_length=15, unique=True)
    email           = models.EmailField(blank=True, null=True)
    address         = models.TextField(blank=True)
    city            = models.CharField(max_length=100, blank=True)
    state           = models.CharField(max_length=100, blank=True)

    # Financial Profile
    monthly_income  = models.DecimalField(max_digits=10, decimal_places=2)
    credit_score    = models.IntegerField(default=650)
    employment_type = models.CharField(max_length=50, default='salaried')

    # Preferences
    preferred_language  = models.CharField(max_length=20, choices=LANGUAGE_CHOICES, default='hindi')
    preferred_contact   = models.CharField(max_length=20, default='call')

    # AI Fields
    risk_level          = models.CharField(max_length=10, choices=RISK_LEVELS, default='low')
    propensity_score    = models.FloatField(default=0.5)  # 0-1 likelihood to pay
    best_call_window    = models.CharField(max_length=50, default='morning')  # morning/afternoon/evening
    sentiment_score     = models.FloatField(default=0.5)  # 0-1 positive sentiment

    # Timestamps
    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'customers'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.phone})"