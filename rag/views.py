import os
from pathlib import Path
from django.conf import settings
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status

from .models import PolicyDocument, RAGQuery
from .rag_service import ingest_document, query_rag
from .conversation import create_session, get_session, clear_session, chat


@api_view(['POST'])
def ingest_policy(request):
    """
    POST /api/rag/ingest/
    Ingest a policy PDF into pgvector

    Body: { "file_name": "collections_policy.pdf" }
    """
    file_name = request.data.get('file_name')
    if not file_name:
        return Response({'error': 'file_name is required'}, status=status.HTTP_400_BAD_REQUEST)

    policies_dir = getattr(settings, 'POLICIES_DIR', Path(settings.BASE_DIR) / 'media' / 'policies')
    file_path = str(policies_dir / file_name)

    if not os.path.exists(file_path):
        return Response({'error': f'File not found: {file_path}'}, status=status.HTTP_404_NOT_FOUND)

    # Create or update document record
    doc, created = PolicyDocument.objects.get_or_create(
        file_path=file_path,
        defaults={'name': file_name.replace('.pdf', '').replace('_', ' ').title()}
    )

    if not created and doc.status == 'ingested':
        # Re-ingest
        doc.status = 'pending'
        doc.save()

    # Run ingestion (sync for now — will move to Celery later)
    result = ingest_document(doc.id)

    if result['success']:
        return Response({
            'success': True,
            'message': f"Successfully ingested {result['chunks']} chunks from {result['pages']} pages",
            'document_id': doc.id,
            'chunks': result['chunks'],
        })
    else:
        return Response({'success': False, 'error': result['error']}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['POST'])
def ask_policy(request):
    """
    POST /api/rag/ask/
    Ask a question about collections policy

    Body: { "question": "What is the PTP policy?", "case_id": 1 }
    """
    question = request.data.get('question')
    if not question:
        return Response({'error': 'question is required'}, status=status.HTTP_400_BAD_REQUEST)

    case_id = request.data.get('case_id')
    case = None
    if case_id:
        try:
            from collections_engine.models import CollectionCase
            case = CollectionCase.objects.get(id=case_id)
        except CollectionCase.DoesNotExist:
            pass

    result = query_rag(
        question=question,
        agent=request.user if request.user.is_authenticated else None,
        case=case,
    )

    return Response(result)


@api_view(['GET'])
def list_documents(request):
    """
    GET /api/rag/documents/
    List all ingested policy documents
    """
    docs = PolicyDocument.objects.all().values(
        'id', 'name', 'status', 'chunk_count', 'created_at'
    )
    return Response(list(docs))


@api_view(['GET'])
def rag_stats(request):
    """
    GET /api/rag/stats/
    RAG system statistics
    """
    total_queries = RAGQuery.objects.count()
    helpful = RAGQuery.objects.filter(helpful=True).count()

    return Response({
        'total_documents': PolicyDocument.objects.filter(status='ingested').count(),
        'total_chunks': sum(
            PolicyDocument.objects.filter(status='ingested').values_list('chunk_count', flat=True)
        ),
        'total_queries': total_queries,
        'helpful_rate': round(helpful / max(total_queries, 1) * 100, 1),
        'recent_questions': list(
            RAGQuery.objects.order_by('-created_at')[:5].values('question', 'response_time', 'created_at')
        ),
    })


@api_view(['POST'])
def submit_feedback(request, query_id):
    """
    POST /api/rag/feedback/<query_id>/
    Agent submits feedback on RAG answer

    Body: { "helpful": true, "note": "Great answer!" }
    """
    try:
        query = RAGQuery.objects.get(id=query_id)
        query.helpful = request.data.get('helpful')
        query.feedback_note = request.data.get('note', '')
        query.save()
        return Response({'success': True})
    except RAGQuery.DoesNotExist:
        return Response({'error': 'Query not found'}, status=status.HTTP_404_NOT_FOUND)


@api_view(['POST'])
def start_conversation(request):
    """
    POST /api/rag/conversation/start/
    Start a new conversation session

    Body: { "case_id": 1 }  (optional)
    """
    case_id = request.data.get('case_id')
    agent_id = request.user.id if request.user.is_authenticated else None

    session_id = create_session(agent_id=agent_id, case_id=case_id)

    return Response({
        'session_id': session_id,
        'message': 'Conversation started. Ask your policy question.',
    })


@api_view(['POST'])
def conversation_chat(request, session_id):
    """
    POST /api/rag/conversation/<session_id>/chat/
    Send a message in an existing conversation

    Body: { "question": "What documents do I need for moratorium?" }
    """
    question = request.data.get('question')
    if not question:
        return Response({'error': 'question is required'}, status=status.HTTP_400_BAD_REQUEST)

    result = chat(session_id=session_id, question=question)

    if 'error' in result:
        return Response(result, status=status.HTTP_400_BAD_REQUEST)

    return Response(result)


@api_view(['GET'])
def conversation_history(request, session_id):
    """
    GET /api/rag/conversation/<session_id>/history/
    Get full conversation history
    """
    session = get_session(session_id)
    if not session:
        return Response({'error': 'Session not found or expired'}, status=status.HTTP_404_NOT_FOUND)

    return Response({
        'session_id': session_id,
        'turn_count': session['turn_count'],
        'history': session['history'],
    })


@api_view(['DELETE'])
def end_conversation(request, session_id):
    """
    DELETE /api/rag/conversation/<session_id>/
    End and clear a conversation session
    """
    clear_session(session_id)
    return Response({'message': 'Conversation ended.'})