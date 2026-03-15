# ─────────────────────────────────────────────
# agent/views.py
# ─────────────────────────────────────────────

from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status


@api_view(['POST'])
def ask(request):
    """
    POST /api/agent/ask/
    Ask the live call assistant anything

    Body: {
        "question": "What is the hardship policy for this customer?",
        "case_id": 1   (optional — adds context)
    }
    """
    from .agent_service import ask_agent

    question = request.data.get('question', '').strip()
    case_id = request.data.get('case_id', None)

    if not question:
        return Response(
            {'error': 'question is required'},
            status=status.HTTP_400_BAD_REQUEST
        )

    result = ask_agent(question=question, case_id=case_id)

    if result['success']:
        return Response(result)
    return Response(result, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
def tools_list(request):
    """
    GET /api/agent/tools/
    List all available agent tools
    """
    from .agent_service import TOOLS
    return Response({
        'tools': [
            {'name': t.name, 'description': t.description}
            for t in TOOLS
        ]
    })


@api_view(['POST'])
def run_eval(request):
    """
    POST /api/agent/eval/
    Run full RAG evaluation — returns accuracy score
    """
    from .rag_eval import run_evaluation
    result = run_evaluation()
    return Response(result)


@api_view(['POST'])
def eval_single(request):
    """
    POST /api/agent/eval/single/
    Evaluate a single question

    Body: {
        "question": "What is PTP?",
        "expected": "Promise to Pay — customer commits to pay on specific date"
    }
    """
    from .rag_eval import run_single_eval
    question = request.data.get('question', '')
    expected = request.data.get('expected', '')

    if not question or not expected:
        from rest_framework.response import Response
        from rest_framework import status
        return Response({'error': 'question and expected are required'}, status=400)

    result = run_single_eval(question, expected)
    from rest_framework.response import Response
    return Response(result)
