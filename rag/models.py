from django.db import models


class PolicyDocument(models.Model):
    """Stores ingested policy documents metadata"""

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('ingested', 'Ingested'),
        ('failed', 'Failed'),
    ]

    name        = models.CharField(max_length=255)
    file_path   = models.CharField(max_length=500)
    file_type   = models.CharField(max_length=10, default='pdf')
    status      = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    chunk_count = models.IntegerField(default=0)
    error       = models.TextField(blank=True)

    created_at  = models.DateTimeField(auto_now_add=True)
    updated_at  = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'policy_documents'

    def __str__(self):
        return f"{self.name} ({self.status})"


class DocumentChunk(models.Model):
    """Individual chunks of policy documents with embeddings"""

    document    = models.ForeignKey(PolicyDocument, on_delete=models.CASCADE, related_name='chunks')
    content     = models.TextField()
    chunk_index = models.IntegerField()
    page_number = models.IntegerField(default=1)

    # Metadata for better retrieval
    section     = models.CharField(max_length=255, blank=True)  # e.g. "Section 3: Early Bucket"
    word_count  = models.IntegerField(default=0)

    # pgvector embedding stored as text (we query via raw SQL)
    # Actual vector stored in pgvector table via raw SQL
    embedding_id = models.IntegerField(null=True, blank=True)  # reference to pgvector table

    created_at  = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'document_chunks'
        ordering = ['document', 'chunk_index']

    def __str__(self):
        return f"{self.document.name} — Chunk {self.chunk_index}"


class RAGQuery(models.Model):
    """Log all RAG queries for evaluation and improvement"""

    question        = models.TextField()
    answer          = models.TextField()
    sources         = models.JSONField(default=list)   # list of chunk ids used
    confidence      = models.FloatField(default=0.0)
    response_time   = models.FloatField(default=0.0)   # seconds

    # Who asked
    agent           = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, blank=True)
    case            = models.ForeignKey('collections_engine.CollectionCase', on_delete=models.SET_NULL, null=True, blank=True)

    # Feedback
    helpful         = models.BooleanField(null=True, blank=True)  # agent feedback
    feedback_note   = models.TextField(blank=True)

    created_at      = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'rag_queries'
        ordering = ['-created_at']

    def __str__(self):
        return f"Query: {self.question[:50]}..."