from rest_framework import generics, filters, status
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.db.models import Count, Avg, Sum
from .models import CollectionCase, CallLog, CommunicationLog
from .serializers import (
    CollectionCaseSerializer,
    CollectionCaseListSerializer,
    CallLogSerializer,
    CommunicationLogSerializer
)


class CollectionCaseListView(generics.ListAPIView):
    """
    GET /api/cases/              — list all cases
    GET /api/cases/?status=open  — filter by status
    GET /api/cases/?ordering=-ai_priority_score — sort by priority
    """
    serializer_class = CollectionCaseListSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['customer__name', 'customer__phone', 'case_number']
    ordering_fields = ['ai_priority_score', 'days_overdue', 'overdue_amount', 'created_at']
    ordering = ['-ai_priority_score']

    def get_queryset(self):
        queryset = CollectionCase.objects.select_related('customer', 'loan').all()
        status_filter = self.request.query_params.get('status')
        bucket = self.request.query_params.get('bucket')
        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if bucket:
            queryset = queryset.filter(bucket=bucket)
        return queryset


class CollectionCaseDetailView(generics.RetrieveUpdateAPIView):
    """
    GET   /api/cases/<id>/       — full case detail with calls
    PATCH /api/cases/<id>/       — update case status
    """
    queryset = CollectionCase.objects.select_related(
        'customer', 'loan'
    ).prefetch_related('calls', 'communications')
    serializer_class = CollectionCaseSerializer


class CallLogListView(generics.ListCreateAPIView):
    """
    GET  /api/calls/             — list all calls
    POST /api/calls/             — log a new call
    """
    queryset = CallLog.objects.select_related('case', 'agent').all()
    serializer_class = CallLogSerializer
    filter_backends = [filters.OrderingFilter]
    ordering = ['-called_at']

    def get_queryset(self):
        queryset = super().get_queryset()
        case_id = self.request.query_params.get('case_id')
        if case_id:
            queryset = queryset.filter(case_id=case_id)
        return queryset


@api_view(['GET'])
def collections_dashboard(request):
    """
    GET /api/cases/dashboard/
    Manager dashboard stats
    """
    cases = CollectionCase.objects.all()
    calls = CallLog.objects.all()

    # Outcome breakdown
    outcome_counts = calls.values('outcome').annotate(count=Count('id'))
    outcomes = {item['outcome']: item['count'] for item in outcome_counts}

    stats = {
        'total_cases':          cases.count(),
        'open_cases':           cases.filter(status='open').count(),
        'in_progress':          cases.filter(status='in_progress').count(),
        'resolved_cases':       cases.filter(status='resolved').count(),
        'total_overdue_amount': float(cases.aggregate(total=Sum('overdue_amount'))['total'] or 0),
        'avg_priority_score':   round(float(cases.aggregate(avg=Avg('ai_priority_score'))['avg'] or 0), 2),
        'total_calls':          calls.count(),
        'ptp_count':            outcomes.get('ptp', 0),
        'hardship_count':       outcomes.get('hardship', 0),
        'no_contact_count':     outcomes.get('no_contact', 0),
        'dispute_count':        outcomes.get('dispute', 0),
        'ptp_rate':             round(outcomes.get('ptp', 0) / max(calls.count(), 1) * 100, 1),
    }
    return Response(stats)


@api_view(['POST'])
def update_call_outcome(request, case_id):
    """
    POST /api/cases/<id>/outcome/
    Update case outcome after call
    """
    try:
        case = CollectionCase.objects.get(id=case_id)
        outcome = request.data.get('outcome')
        notes = request.data.get('notes', '')

        # Update case status based on outcome
        if outcome in ['ptp', 'partial']:
            case.status = 'in_progress'
        elif outcome == 'hardship':
            case.status = 'in_progress'
        elif outcome == 'dispute':
            case.status = 'escalated'

        case.save()

        return Response({
            'success': True,
            'case_number': case.case_number,
            'new_status': case.status,
            'outcome': outcome
        })

    except CollectionCase.DoesNotExist:
        return Response({'error': 'Case not found'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['POST'])
def score_case(request, case_id):
    from .scoring_service import score_customer
    result = score_customer(case_id)
    if result['success']:
        return Response(result)
    return Response(result, status=404)


@api_view(['POST'])
def score_all_cases(request):
    from .scoring_service import score_all_open_cases
    result = score_all_open_cases()
    return Response(result)