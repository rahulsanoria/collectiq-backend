from django.db import models
from customers.models import Customer
from loans.models import Loan


class CollectionCase(models.Model):
    """A collection case created when EMI is overdue"""

    STATUS_CHOICES = [
        ('open', 'Open'),
        ('in_progress', 'In Progress'),
        ('resolved', 'Resolved'),
        ('escalated', 'Escalated'),
    ]

    BUCKET_CHOICES = [
        ('early', 'Early (1-30 days)'),
        ('mid', 'Mid (31-60 days)'),
        ('late', 'Late (61-90 days)'),
        ('npa', 'NPA (90+ days)'),
    ]

    # Relationships
    customer    = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='cases')
    loan        = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name='cases')

    # Case Details
    case_number     = models.CharField(max_length=50, unique=True)
    bucket          = models.CharField(max_length=10, choices=BUCKET_CHOICES, default='early')
    days_overdue    = models.IntegerField(default=0)
    overdue_amount  = models.DecimalField(max_digits=10, decimal_places=2)
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default='open')

    # AI Generated Fields
    ai_priority_score   = models.FloatField(default=0.5)    # 0-1 how urgent
    ai_strategy         = models.TextField(blank=True)       # AI suggested approach
    ai_best_time        = models.CharField(max_length=50, blank=True)  # best time to call

    # Timestamps
    created_at      = models.DateTimeField(auto_now_add=True)
    updated_at      = models.DateTimeField(auto_now=True)
    resolved_at     = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'collection_cases'
        ordering = ['-ai_priority_score', '-days_overdue']

    def __str__(self):
        return f"{self.case_number} - {self.customer.name}"


class CallLog(models.Model):
    """Every call made by collections agent"""

    OUTCOME_CHOICES = [
        ('ptp', 'Promise to Pay'),
        ('partial', 'Partial Payment'),
        ('hardship', 'Hardship Case'),
        ('dispute', 'Dispute'),
        ('no_contact', 'No Contact'),
        ('callback', 'Callback Requested'),
    ]

    SENTIMENT_CHOICES = [
        ('positive', 'Positive'),
        ('neutral', 'Neutral'),
        ('negative', 'Negative'),
        ('hostile', 'Hostile'),
    ]

    # Relationships
    case        = models.ForeignKey(CollectionCase, on_delete=models.CASCADE, related_name='calls')
    agent       = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True)

    # Call Details
    called_at       = models.DateTimeField()
    duration_secs   = models.IntegerField(default=0)
    outcome         = models.CharField(max_length=20, choices=OUTCOME_CHOICES, blank=True)

    # PTP Details
    ptp_date        = models.DateField(blank=True, null=True)
    ptp_amount      = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)

    # Recording
    recording_url   = models.URLField(blank=True)  # S3 URL
    transcript      = models.TextField(blank=True)  # AWS Transcribe output

    # AI Generated Fields
    ai_summary          = models.TextField(blank=True)      # AI call summary
    ai_outcome          = models.CharField(max_length=20, blank=True)   # AI detected outcome
    ai_sentiment        = models.CharField(max_length=20, choices=SENTIMENT_CHOICES, blank=True)
    ai_sentiment_score  = models.FloatField(blank=True, null=True)
    ai_compliance_flag  = models.BooleanField(default=False)  # compliance violation detected
    agent_notes         = models.TextField(blank=True)      # manual notes by agent

    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'call_logs'
        ordering = ['-called_at']

    def __str__(self):
        return f"{self.case.case_number} - {self.called_at} - {self.outcome}"


class CommunicationLog(models.Model):
    """WhatsApp / SMS / Email sent to customer"""

    CHANNEL_CHOICES = [
        ('whatsapp', 'WhatsApp'),
        ('sms', 'SMS'),
        ('email', 'Email'),
    ]

    STATUS_CHOICES = [
        ('sent', 'Sent'),
        ('delivered', 'Delivered'),
        ('read', 'Read'),
        ('failed', 'Failed'),
        ('responded', 'Responded'),
    ]

    # Relationships
    case        = models.ForeignKey(CollectionCase, on_delete=models.CASCADE, related_name='communications')

    # Message Details
    channel         = models.CharField(max_length=20, choices=CHANNEL_CHOICES)
    message         = models.TextField()
    language        = models.CharField(max_length=20, default='hindi')
    status          = models.CharField(max_length=20, choices=STATUS_CHOICES, default='sent')

    # AI Fields
    ai_generated    = models.BooleanField(default=True)     # was this AI generated?
    variant         = models.CharField(max_length=10, default='A')  # A/B testing variant

    sent_at         = models.DateTimeField(auto_now_add=True)
    delivered_at    = models.DateTimeField(blank=True, null=True)
    responded_at    = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'communication_logs'
        ordering = ['-sent_at']

    def __str__(self):
        return f"{self.case.case_number} - {self.channel} - {self.status}"
