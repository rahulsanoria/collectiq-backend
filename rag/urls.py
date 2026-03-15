from django.urls import path
from . import views

urlpatterns = [
    # Document ingestion
    path('rag/ingest/', views.ingest_policy, name='rag-ingest'),
    path('rag/documents/', views.list_documents, name='rag-documents'),

    # Single question (no memory)
    path('rag/ask/', views.ask_policy, name='rag-ask'),

    # Multi-turn conversation (with memory)
    path('rag/conversation/start/', views.start_conversation, name='conv-start'),
    path('rag/conversation/<str:session_id>/chat/', views.conversation_chat, name='conv-chat'),
    path('rag/conversation/<str:session_id>/history/', views.conversation_history, name='conv-history'),
    path('rag/conversation/<str:session_id>/', views.end_conversation, name='conv-end'),

    # Stats + feedback
    path('rag/stats/', views.rag_stats, name='rag-stats'),
    path('rag/feedback/<int:query_id>/', views.submit_feedback, name='rag-feedback'),
]