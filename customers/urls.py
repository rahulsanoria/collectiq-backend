from django.urls import path
from . import views

urlpatterns = [
    path('customers/', views.CustomerListView.as_view(), name='customer-list'),
    path('customers/stats/', views.customer_stats, name='customer-stats'),
    path('customers/<int:pk>/', views.CustomerDetailView.as_view(), name='customer-detail'),
]
