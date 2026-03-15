from django.urls import path
from . import views

urlpatterns = [
    path('transcription/process/<int:call_id>/', views.process_call_view, name='process-call'),
    path('transcription/analyze/', views.analyze_text, name='analyze-text'),
    path('transcription/calls/<int:call_id>/', views.call_analysis, name='call-analysis'),
    path('transcription/pending/', views.pending_analysis, name='pending-analysis'),
]