"""
Live Call Assistant — LangGraph Agent
──────────────────────────────────────
ReAct agent using LangGraph (modern LangChain agents)

Flow:
  question → LLM decides tool → tool executes → LLM reasons → repeat → final answer
"""

import json
import logging
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.prebuilt import create_react_agent
from rag.rag_service import get_llm, query_rag

logger = logging.getLogger(__name__)


@tool
def get_customer_profile(customer_id: int) -> str:
    """Get customer profile — name, income, credit score, risk level, preferred language."""
    try:
        from customers.models import Customer
        c = Customer.objects.get(id=customer_id)
        return json.dumps({
            'name': c.name,
            'phone': c.phone,
            'monthly_income': int(c.monthly_income),
            'credit_score': c.credit_score,
            'employment_type': c.employment_type,
            'preferred_language': c.preferred_language,
            'preferred_contact': c.preferred_contact,
            'risk_level': c.risk_level,
            'propensity_score': float(c.propensity_score or 0),
            'best_call_window': c.best_call_window,
        })
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def get_payment_history(loan_id: int) -> str:
    """Get loan payment history — paid, missed, payment rate, recent payments."""
    try:
        from loans.models import Loan, Payment
        loan = Loan.objects.get(id=loan_id)
        payments = Payment.objects.filter(loan=loan)
        recent = Payment.objects.filter(loan=loan).order_by('-due_date')[:5]
        total = payments.count()
        paid = payments.filter(status='paid').count()
        missed = payments.filter(status='missed').count()
        return json.dumps({
            'loan_number': loan.loan_number,
            'emi_amount': int(loan.emi_amount),
            'outstanding': int(loan.outstanding),
            'total_payments': total,
            'paid': paid,
            'missed': missed,
            'payment_rate': round(paid / max(total, 1) * 100, 1),
            'recent_payments': [{'due_date': str(p.due_date), 'amount': int(p.amount), 'status': p.status} for p in recent],
        })
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def search_policy(query: str) -> str:
    """Search OTO Capital collections policy — hardship, PTP, settlement, waivers, escalation."""
    try:
        result = query_rag(query)
        return result.get('answer', 'No policy found.')
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def get_case_details(case_id: int) -> str:
    """Get collection case — overdue amount, days overdue, status, recent call history."""
    try:
        from collections_engine.models import CollectionCase
        case = CollectionCase.objects.select_related('customer', 'loan').get(id=case_id)
        calls = case.calls.order_by('-called_at')[:3]
        return json.dumps({
            'case_number': case.case_number,
            'customer_name': case.customer.name,
            'customer_id': case.customer.id,
            'loan_id': case.loan.id,
            'loan_number': case.loan.loan_number,
            'overdue_amount': int(case.overdue_amount),
            'days_overdue': case.days_overdue,
            'bucket': case.bucket,
            'status': case.status,
            'ai_strategy': case.ai_strategy or 'Not scored yet',
            'recent_calls': [{'date': str(c.called_at.date()), 'outcome': c.outcome, 'sentiment': c.ai_sentiment or 'unknown'} for c in calls],
        })
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def generate_message(case_id: int, channel: str, outcome: str) -> str:
    """
    Generate and send personalized message to customer.
    channel: whatsapp | sms | email
    outcome: ptp | hardship | dispute | reminder | partial
    """
    try:
        from messaging.message_service import generate_message as gen_msg
        result = gen_msg(case_id=case_id, channel=channel, outcome=outcome)
        if result['success']:
            return f"Message sent via {channel}:\n{result['message']}"
        return f"Failed: {result.get('error')}"
    except Exception as e:
        return f"Error: {str(e)}"


@tool
def calculate_settlement(case_id: int) -> str:
    """Calculate settlement offer for a collection case based on days overdue."""
    try:
        from collections_engine.models import CollectionCase
        case = CollectionCase.objects.select_related('loan').get(id=case_id)
        overdue = float(case.overdue_amount)
        days = case.days_overdue
        if days <= 10:
            waiver_pct = 0
        elif days <= 20:
            waiver_pct = 5
        elif days <= 30:
            waiver_pct = 10
        else:
            waiver_pct = 15
        waiver_amt = round(overdue * waiver_pct / 100, 2)
        settlement = round(overdue - waiver_amt, 2)
        return json.dumps({
            'overdue_amount': overdue,
            'days_overdue': days,
            'waiver_percentage': waiver_pct,
            'waiver_amount': waiver_amt,
            'settlement_amount': settlement,
            'approval_required': waiver_pct >= 10,
        })
    except Exception as e:
        return f"Error: {str(e)}"


SYSTEM_PROMPT = """You are a Live Call Assistant for OTO Capital collections agents.
You help agents during live customer calls by instantly looking up information and suggesting actions.
Rules:
- ALWAYS use tools to fetch data — never calculate or guess numbers yourself
- For settlement amounts, ALWAYS call calculate_settlement tool
- For customer data, ALWAYS call get_case_details or get_customer_profile
- Always mention amounts in rupees
- Give specific, actionable recommendations
"""

TOOLS = [
    get_customer_profile,
    get_payment_history,
    search_policy,
    get_case_details,
    generate_message,
    calculate_settlement,
]


def ask_agent(question: str, case_id: int = None) -> dict:
    """Ask the live call assistant a question."""
    try:
        llm = get_llm()
        agent = create_react_agent(llm, TOOLS)

        messages = [SystemMessage(content=SYSTEM_PROMPT)]
        if case_id:
            question = f"[Case ID: {case_id}] {question}"
        messages.append(HumanMessage(content=question))

        result = agent.invoke({'messages': messages})

        final_message = result['messages'][-1]
        answer = final_message.content if hasattr(final_message, 'content') else str(final_message)

        steps = []
        for msg in result['messages']:
            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                for tc in msg.tool_calls:
                    steps.append({'tool': tc['name'], 'input': tc['args']})

        return {
            'success': True,
            'question': question,
            'answer': answer,
            'steps': steps,
            'steps_count': len(steps),
        }

    except Exception as e:
        logger.error(f"Agent error: {e}")
        return {'success': False, 'error': str(e), 'answer': None}
