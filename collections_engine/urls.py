from django.urls import path
from . import views

urlpatterns = [
    path('cases/', views.CollectionCaseListView.as_view(), name='case-list'),
    path('cases/dashboard/', views.collections_dashboard, name='dashboard'),
    path('cases/<int:pk>/', views.CollectionCaseDetailView.as_view(), name='case-detail'),
    path('cases/<int:case_id>/outcome/', views.update_call_outcome, name='update-outcome'),
    path('calls/', views.CallLogListView.as_view(), name='call-list'),
    path('cases/score-all/', views.score_all_cases, name='score-all'),
    path('cases/<int:case_id>/score/', views.score_case, name='score-case'),
]
