"""
Propensity Score Engine
────────────────────────
Uses LLM as expert credit analyst to score customers.

Flow:
  Customer data → LLM analysis → structured score + strategy
"""

import json
import logging
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from rag.rag_service import get_llm

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# MAIN SCORING FUNCTION
# ─────────────────────────────────────────────

def score_customer(case_id: int) -> dict:
    """
    Score a collection case using LLM.
    Returns propensity score + strategy + recommended action.
    """
    from collections_engine.models import CollectionCase

    try:
        case = CollectionCase.objects.select_related(
            'customer', 'loan'
        ).prefetch_related(
            'calls', 'loan__payments'
        ).get(id=case_id)
    except CollectionCase.DoesNotExist:
        return {'success': False, 'error': f'Case {case_id} not found'}

    # Build customer profile
    profile = _build_profile(case)

    # Score with LLM
    result = _llm_score(profile)

    if not result['success']:
        return result

    score_data = result['score']

    # Update case with AI scores
    case.ai_priority_score = score_data.get('propensity_score', 0.5)
    case.ai_strategy = score_data.get('best_approach', '')
    case.ai_best_time = score_data.get('best_time', case.customer.best_call_window)
    case.save()

    # Update customer propensity score
    customer = case.customer
    customer.propensity_score = score_data.get('propensity_score', 0.5)
    customer.risk_level = score_data.get('risk_level', 'medium')
    customer.best_call_window = score_data.get('best_time', customer.best_call_window)
    customer.save()

    return {
        'success': True,
        'case_id': case_id,
        'customer_name': case.customer.name,
        'propensity_score': score_data.get('propensity_score'),
        'risk_level': score_data.get('risk_level'),
        'reasoning': score_data.get('reasoning'),
        'recommended_action': score_data.get('recommended_action'),
        'best_approach': score_data.get('best_approach'),
        'best_time': score_data.get('best_time'),
        'urgency': score_data.get('urgency'),
    }


def score_all_open_cases() -> dict:
    """Score all open collection cases"""
    from collections_engine.models import CollectionCase

    open_cases = CollectionCase.objects.filter(
        status__in=['open', 'in_progress']
    ).values_list('id', flat=True)

    results = {'scored': 0, 'failed': 0, 'cases': []}

    for case_id in open_cases:
        result = score_customer(case_id)
        if result['success']:
            results['scored'] += 1
            results['cases'].append({
                'case_id': case_id,
                'propensity_score': result['propensity_score'],
                'risk_level': result['risk_level'],
                'recommended_action': result['recommended_action'],
            })
        else:
            results['failed'] += 1

    # Sort by propensity score descending
    results['cases'].sort(key=lambda x: x['propensity_score'], reverse=True)
    return results


# ─────────────────────────────────────────────
# BUILD CUSTOMER PROFILE
# ─────────────────────────────────────────────

def _build_profile(case) -> dict:
    """Extract all relevant signals from case"""
    customer = case.customer
    loan = case.loan
    payments = loan.payments.all()
    calls = case.calls.all()

    # Payment history analysis
    total_payments = payments.count()
    paid_payments = payments.filter(status='paid').count()
    missed_payments = payments.filter(status='missed').count()
    payment_rate = round(paid_payments / max(total_payments, 1) * 100, 1)

    # Call history
    total_calls = calls.count()
    last_outcome = calls.order_by('-called_at').first()
    last_call_outcome = last_outcome.outcome if last_outcome else 'none'
    last_sentiment = last_outcome.ai_sentiment if last_outcome else 'neutral'

    # PTP history
    ptp_calls = calls.filter(outcome='ptp').count()
    kept_ptp = calls.filter(outcome='ptp', ptp_date__isnull=False).count()
    ptp_keep_rate = round(kept_ptp / max(ptp_calls, 1) * 100)

    return {
        # Customer
        'name': customer.name,
        'monthly_income': int(customer.monthly_income),
        'credit_score': customer.credit_score,
        'employment_type': customer.employment_type,
        'preferred_language': customer.preferred_language,
        'preferred_contact': customer.preferred_contact,

        # Loan
        'loan_number': loan.loan_number,
        'emi_amount': int(loan.emi_amount),
        'outstanding': int(loan.outstanding),
        'tenure_months': loan.tenure_months,
        'emis_paid': loan.emis_paid,
        'emis_remaining': loan.emis_remaining,
        'missed_emis': loan.missed_emis,

        # Overdue
        'days_overdue': case.days_overdue,
        'overdue_amount': int(case.overdue_amount),
        'bucket': case.bucket,

        # Payment history
        'total_payments': total_payments,
        'payment_rate': payment_rate,
        'missed_payments': missed_payments,

        # Call history
        'total_calls': total_calls,
        'last_call_outcome': last_call_outcome,
        'last_sentiment': last_sentiment,
        'ptp_keep_rate': ptp_keep_rate,

        # Derived
        'foir': round(int(loan.emi_amount) / max(int(customer.monthly_income), 1) * 100, 1),
    }


# ─────────────────────────────────────────────
# LLM SCORING
# ─────────────────────────────────────────────

def _llm_score(profile: dict) -> dict:
    """Use LLM to score customer like an expert credit analyst"""

    llm = get_llm()

    prompt = PromptTemplate(
        input_variables=['profile'],
        template="""You are an expert collections analyst for OTO Capital, an Indian two-wheeler lending company.

Analyze this customer profile and predict their likelihood to pay their overdue EMI.

Customer Profile:
{profile}

Scoring Guidelines:
- Credit score > 700 = positive signal
- Payment rate > 80% = strong positive signal
- Days overdue < 10 = easier to collect
- Last sentiment positive = higher likelihood
- FOIR < 40% = customer can afford EMI
- Missed EMIs > 3 = high risk
- Employment: salaried > self_employed > business (stability)
- PTP keep rate > 70% = trustworthy customer

Return ONLY a valid JSON object:
{{
    "propensity_score": 0.0,
    "risk_level": "low|medium|high",
    "reasoning": "2-3 sentence explanation of the score",
    "recommended_action": "call|whatsapp|escalate|hardship_program",
    "best_approach": "specific strategy for agent in 1-2 sentences",
    "best_time": "morning|afternoon|evening",
    "urgency": "low|medium|high"
}}

Rules:
- propensity_score must be between 0.0 and 1.0
- Be realistic — most early bucket scores are 0.4-0.8
- JSON only, no explanation outside JSON:"""
    )

    chain = prompt | llm | StrOutputParser()

    try:
        raw = chain.invoke({'profile': json.dumps(profile, indent=2)})

        # Clean markdown if present
        cleaned = raw.strip()
        if '```' in cleaned:
            cleaned = cleaned.split('```')[1]
            if cleaned.startswith('json'):
                cleaned = cleaned[4:]

        cleaned = cleaned.strip()

        # Repair incomplete JSON — add closing brace if missing
        if not cleaned.endswith('}'):
            cleaned = cleaned + '}'

        score_data = json.loads(cleaned)

        # Validate score range
        score = score_data.get('propensity_score', 0.5)
        score_data['propensity_score'] = max(0.0, min(1.0, float(score)))

        return {'success': True, 'score': score_data}

    except json.JSONDecodeError as e:
        logger.error(f"Score parse error: {e}\nRaw: {raw}")
        return {'success': False, 'error': 'Could not parse score response'}
    except Exception as e:
        logger.error(f"Scoring error: {e}")
        return {'success': False, 'error': str(e)}
