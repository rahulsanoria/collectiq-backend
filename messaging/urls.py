from django.urls import path
from . import views

urlpatterns = [
    path('messaging/send/<int:case_id>/', views.send_message, name='send-message'),
    path('messaging/bulk/', views.send_bulk, name='send-bulk'),
    path('messaging/ab-test/<int:case_id>/', views.ab_test, name='ab-test'),
    path('messaging/history/<int:case_id>/', views.message_history, name='message-history'),
    path('messaging/stats/', views.messaging_stats, name='messaging-stats'),
]