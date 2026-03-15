from django.urls import path
from . import views

urlpatterns = [
    path('agent/ask/', views.ask, name='agent-ask'),
    path('agent/tools/', views.tools_list, name='agent-tools'),
    path('agent/eval/', views.run_eval, name='agent-eval'),
    path('agent/eval/single/', views.eval_single, name='agent-eval-single'),
]