# ─────────────────────────────────────────────
# messaging/views.py
# ─────────────────────────────────────────────

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status


@api_view(['POST'])
def send_message(request, case_id):
    """
    POST /api/messaging/send/<case_id>/
    Generate and send personalized message for a case

    Body: {
        "channel": "whatsapp|sms|email",
        "outcome": "ptp|hardship|dispute|reminder",
        "variant": "A|B"
    }
    """
    from .message_service import generate_message

    channel = request.data.get('channel', 'whatsapp')
    outcome = request.data.get('outcome', None)
    variant = request.data.get('variant', 'A')

    result = generate_message(
        case_id=case_id,
        channel=channel,
        outcome=outcome,
        variant=variant,
    )

    if result['success']:
        return Response(result)
    return Response(result, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
def send_bulk(request):
    """
    POST /api/messaging/bulk/
    Send messages to multiple cases

    Body: {
        "case_ids": [1, 2, 3],
        "channel": "whatsapp",
        "outcome": "reminder"
    }
    """
    from .message_service import send_bulk_messages

    case_ids = request.data.get('case_ids', [])
    channel = request.data.get('channel', None)
    outcome = request.data.get('outcome', 'reminder')

    if not case_ids:
        return Response({'error': 'case_ids is required'}, status=status.HTTP_400_BAD_REQUEST)

    result = send_bulk_messages(case_ids=case_ids, channel=channel, outcome=outcome)
    return Response(result)


@api_view(['POST'])
def ab_test(request, case_id):
    """
    POST /api/messaging/ab-test/<case_id>/
    Generate both A and B variants for comparison

    Body: { "channel": "whatsapp", "outcome": "ptp" }
    """
    from .message_service import generate_message

    channel = request.data.get('channel', 'whatsapp')
    outcome = request.data.get('outcome', 'reminder')

    variant_a = generate_message(case_id=case_id, channel=channel, outcome=outcome, variant='A')
    variant_b = generate_message(case_id=case_id, channel=channel, outcome=outcome, variant='B')

    return Response({
        'case_id': case_id,
        'channel': channel,
        'outcome': outcome,
        'variant_a': variant_a.get('message'),
        'variant_b': variant_b.get('message'),
        'language': variant_a.get('language'),
    })


@api_view(['GET'])
def message_history(request, case_id):
    """
    GET /api/messaging/history/<case_id>/
    Get all messages sent for a case
    """
    from collections_engine.models import CommunicationLog

    logs = CommunicationLog.objects.filter(
        case_id=case_id
    ).order_by('-sent_at').values(
        'id', 'channel', 'message', 'language',
        'status', 'variant', 'ai_generated', 'sent_at'
    )
    return Response(list(logs))


@api_view(['GET'])
def messaging_stats(request):
    """
    GET /api/messaging/stats/
    Message delivery and response stats
    """
    from collections_engine.models import CommunicationLog
    from django.db.models import Count

    total = CommunicationLog.objects.count()
    by_channel = CommunicationLog.objects.values('channel').annotate(count=Count('id'))
    by_status = CommunicationLog.objects.values('status').annotate(count=Count('id'))
    by_variant = CommunicationLog.objects.values('variant').annotate(count=Count('id'))

    responded = CommunicationLog.objects.filter(status='responded').count()

    return Response({
        'total_messages': total,
        'response_rate': round(responded / max(total, 1) * 100, 1),
        'by_channel': {item['channel']: item['count'] for item in by_channel},
        'by_status': {item['status']: item['count'] for item in by_status},
        'ab_test': {item['variant']: item['count'] for item in by_variant},
    })