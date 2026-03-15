# ─────────────────────────────────────────────
# transcription/views.py
# ─────────────────────────────────────────────

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status
from collections_engine.models import CallLog
from .transcript_service import process_call, analyze_transcript, mock_transcribe


@api_view(['POST'])
def process_call_view(request, call_id):
    """
    POST /api/transcription/process/<call_id>/
    Process a call recording — transcribe + analyze + save
    """
    result = process_call(call_id)

    if result['success']:
        return Response(result)
    return Response(result, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
def analyze_text(request):
    """
    POST /api/transcription/analyze/
    Analyze a raw transcript text directly (for testing)

    Body: { "transcript": "Agent: Hello... Customer: ..." }
    """
    transcript = request.data.get('transcript')
    if not transcript:
        return Response({'error': 'transcript is required'}, status=status.HTTP_400_BAD_REQUEST)

    result = analyze_transcript(transcript)
    return Response(result)


@api_view(['GET'])
def call_analysis(request, call_id):
    """
    GET /api/transcription/calls/<call_id>/
    Get AI analysis for a specific call
    """
    try:
        call = CallLog.objects.select_related('case__customer', 'agent').get(id=call_id)
        return Response({
            'call_id': call_id,
            'case_number': call.case.case_number,
            'customer_name': call.case.customer.name,
            'agent_name': call.agent.get_full_name() if call.agent else None,
            'called_at': call.called_at,
            'duration_secs': call.duration_secs,
            'transcript': call.transcript,
            'ai_summary': call.ai_summary,
            'ai_outcome': call.ai_outcome,
            'ai_sentiment': call.ai_sentiment,
            'ai_sentiment_score': call.ai_sentiment_score,
            'ai_compliance_flag': call.ai_compliance_flag,
            'ptp_date': call.ptp_date,
            'ptp_amount': call.ptp_amount,
        })
    except CallLog.DoesNotExist:
        return Response({'error': 'Call not found'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['GET'])
def pending_analysis(request):
    """
    GET /api/transcription/pending/
    List calls that have recordings but no AI analysis yet
    """
    pending = CallLog.objects.filter(
        recording_url__isnull=False,
        ai_summary=''
    ).select_related('case__customer')[:20]

    return Response([{
        'call_id': c.id,
        'case_number': c.case.case_number,
        'customer_name': c.case.customer.name,
        'called_at': c.called_at,
        'recording_url': c.recording_url,
    } for c in pending])
