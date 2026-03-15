"""
Message Generator Service
──────────────────────────
Flow:
  case + outcome + customer data
        ↓
  LLM generates personalized message
        ↓
  Mock send (Day 14: swap with real Twilio/SES)
"""

import json
import logging
from django.conf import settings
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from rag.rag_service import get_llm

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# LANGUAGE CONFIG
# ─────────────────────────────────────────────

LANGUAGE_INSTRUCTIONS = {
    'hindi':    'Write in Hindi (Devanagari script or Hinglish — mix of Hindi and English)',
    'english':  'Write in clear, simple English',
    'telugu':   'Write in Telugu script',
    'tamil':    'Write in Tamil script',
    'marathi':  'Write in Marathi',
    'kannada':  'Write in Kannada script',
    'gujarati': 'Write in Gujarati script',
    'bengali':  'Write in Bengali script',
}

# Message length limits per channel
CHANNEL_LIMITS = {
    'whatsapp': 1000,
    'sms':      160,
    'email':    2000,
}


# ─────────────────────────────────────────────
# STEP 1: GENERATE MESSAGE
# ─────────────────────────────────────────────

def generate_message(
    case_id: int,
    channel: str = 'whatsapp',
    outcome: str = None,
    variant: str = 'A',
) -> dict:
    """
    Generate personalized message for a collection case.

    Args:
        case_id:  CollectionCase ID
        channel:  whatsapp | sms | email
        outcome:  ptp | hardship | dispute | no_contact | partial | reminder
        variant:  A | B (for A/B testing)
    """
    from collections_engine.models import CollectionCase

    try:
        case = CollectionCase.objects.select_related(
            'customer', 'loan'
        ).get(id=case_id)
    except CollectionCase.DoesNotExist:
        return {'success': False, 'error': f'Case {case_id} not found'}

    customer = case.customer
    loan = case.loan

    # Use last call outcome if not provided
    if not outcome:
        last_call = case.calls.order_by('-called_at').first()
        outcome = last_call.ai_outcome if last_call else 'reminder'

    # Build customer context
    customer_context = {
        'name': customer.name.split()[0],  # first name only
        'full_name': customer.name,
        'language': customer.preferred_language,
        'overdue_amount': int(case.overdue_amount),
        'emi_amount': int(loan.emi_amount),
        'days_overdue': case.days_overdue,
        'loan_number': loan.loan_number,
        'outcome': outcome,
        'channel': channel,
    }

    # Generate message
    message = _generate_with_llm(customer_context, channel, outcome, variant)

    if not message:
        return {'success': False, 'error': 'Failed to generate message'}

    # Enforce channel length limit
    limit = CHANNEL_LIMITS.get(channel, 1000)
    if len(message) > limit:
        message = message[:limit-3] + '...'

    # Save to CommunicationLog
    from collections_engine.models import CommunicationLog
    log = CommunicationLog.objects.create(
        case=case,
        channel=channel,
        message=message,
        language=customer.preferred_language,
        status='sent',
        ai_generated=True,
        variant=variant,
    )

    # Mock send
    send_result = mock_send(
        channel=channel,
        recipient=customer.phone if channel in ['whatsapp', 'sms'] else customer.email,
        message=message,
    )

    return {
        'success': True,
        'log_id': log.id,
        'channel': channel,
        'recipient': customer.phone if channel != 'email' else customer.email,
        'message': message,
        'language': customer.preferred_language,
        'outcome': outcome,
        'variant': variant,
        'sent': send_result['sent'],
        'character_count': len(message),
    }


# ─────────────────────────────────────────────
# STEP 2: LLM MESSAGE GENERATION
# ─────────────────────────────────────────────

def _generate_with_llm(context: dict, channel: str, outcome: str, variant: str) -> str:
    """Generate personalized message using LLM"""

    language_instruction = LANGUAGE_INSTRUCTIONS.get(
        context['language'], 'Write in Hindi or English'
    )

    # Outcome-specific instructions
    outcome_instructions = {
        'ptp': """
Customer promised to pay. Send a warm confirmation message.
Include: thank them, confirm the amount, remind them of the date, provide payment link.
Tone: warm, appreciative, encouraging.""",

        'hardship': """
Customer is facing financial hardship. Send an empathetic support message.
Include: acknowledge their difficulty, mention hardship program, next steps.
Tone: very empathetic, supportive, no pressure whatsoever.""",

        'dispute': """
Customer raised a dispute about payment. Send acknowledgment message.
Include: acknowledge their concern, confirm ticket raised, timeline for resolution.
Tone: apologetic, reassuring, professional.""",

        'no_contact': """
Could not reach customer. Send a gentle reminder message.
Include: missed EMI amount, easy payment link, contact number.
Tone: gentle, non-threatening, helpful.""",

        'partial': """
Customer agreed to partial payment. Send confirmation.
Include: confirm partial amount, remind of remaining balance date, payment link.
Tone: positive, encouraging.""",

        'reminder': """
General EMI reminder. Send friendly payment reminder.
Include: amount due, due date, payment link, helpline number.
Tone: friendly, helpful, non-threatening.""",
    }

    # A/B variant instructions
    variant_instruction = {
        'A': 'Use a warm, conversational tone. Address customer by first name.',
        'B': 'Use a more formal tone. Include specific consequences of non-payment politely.',
    }.get(variant, 'Use a warm, conversational tone.')

    channel_instruction = {
        'whatsapp': 'Keep under 300 words. Use line breaks for readability. Can use emojis sparingly.',
        'sms':      'Keep under 160 characters. Very concise. Include payment link.',
        'email':    'Professional email format with subject line. Can be detailed.',
    }.get(channel, 'Keep concise.')

    llm = get_llm()

    prompt = PromptTemplate(
        input_variables=[
            'name', 'full_name', 'overdue_amount', 'emi_amount',
            'days_overdue', 'loan_number', 'language_instruction',
            'outcome_instruction', 'variant_instruction', 'channel_instruction'
        ],
        template="""You are a collections communication specialist for OTO Capital, an Indian two-wheeler lending company.

Generate a personalized {channel} message for this customer:
- Name: {name} ({full_name})
- Overdue Amount: ₹{overdue_amount}
- EMI Amount: ₹{emi_amount}
- Days Overdue: {days_overdue}
- Loan Number: {loan_number}

Language: {language_instruction}
Situation: {outcome_instruction}
Style: {variant_instruction}
Format: {channel_instruction}

RULES:
- Never threaten or use aggressive language
- Always include OTO Capital helpline: 1800-XXX-XXXX
- Always include payment link: pay.otocapital.in
- Be empathetic and solution-focused
- RBI compliant — no coercive language

Generate ONLY the message text, nothing else:"""
    )

    chain = prompt | llm | StrOutputParser()

    try:
        message = chain.invoke({
            'name': context['name'],
            'full_name': context['full_name'],
            'overdue_amount': context['overdue_amount'],
            'emi_amount': context['emi_amount'],
            'days_overdue': context['days_overdue'],
            'loan_number': context['loan_number'],
            'channel': channel,
            'language_instruction': language_instruction,
            'outcome_instruction': outcome_instructions.get(outcome, outcome_instructions['reminder']),
            'variant_instruction': variant_instruction,
            'channel_instruction': channel_instruction,
        })
        return message.strip()
    except Exception as e:
        logger.error(f"LLM generation error: {e}")
        return None


# ─────────────────────────────────────────────
# STEP 3: MOCK SEND (swap Day 14)
# ─────────────────────────────────────────────

def mock_send(channel: str, recipient: str, message: str) -> dict:
    """
    Mock message sending.
    Day 14 replacements:
      whatsapp → Meta WhatsApp Business API / Twilio
      sms      → AWS SNS / Twilio
      email    → AWS SES / SendGrid
    """
    logger.info(f"[MOCK] Sending {channel} to {recipient}: {message[:50]}...")
    return {
        'sent': True,
        'channel': channel,
        'recipient': recipient,
        'provider': 'mock',
        'message_id': f'mock_{channel}_{recipient[-4:]}',
    }


def send_whatsapp(phone: str, message: str) -> dict:
    """Day 14: Real WhatsApp via Twilio"""
    # from twilio.rest import Client
    # client = Client(settings.TWILIO_SID, settings.TWILIO_TOKEN)
    # msg = client.messages.create(
    #     from_='whatsapp:+14155238886',
    #     to=f'whatsapp:{phone}',
    #     body=message
    # )
    # return {'sent': True, 'message_id': msg.sid}
    raise NotImplementedError("Configure Twilio on Day 14")


def send_sms(phone: str, message: str) -> dict:
    """Day 14: Real SMS via AWS SNS"""
    # import boto3
    # sns = boto3.client('sns', region_name='ap-south-1')
    # response = sns.publish(PhoneNumber=phone, Message=message)
    # return {'sent': True, 'message_id': response['MessageId']}
    raise NotImplementedError("Configure AWS SNS on Day 14")


def send_email(email: str, message: str, subject: str = None) -> dict:
    """Day 14: Real email via AWS SES"""
    # import boto3
    # ses = boto3.client('ses', region_name='ap-south-1')
    # ses.send_email(
    #     Source='collections@otocapital.in',
    #     Destination={'ToAddresses': [email]},
    #     Message={
    #         'Subject': {'Data': subject or 'OTO Capital EMI Reminder'},
    #         'Body': {'Text': {'Data': message}}
    #     }
    # )
    raise NotImplementedError("Configure AWS SES on Day 14")


# ─────────────────────────────────────────────
# BULK MESSAGING
# ─────────────────────────────────────────────

def send_bulk_messages(case_ids: list, channel: str = None, outcome: str = 'reminder') -> dict:
    """
    Send messages to multiple cases.
    Uses customer's preferred channel if channel not specified.
    """
    results = {'success': 0, 'failed': 0, 'messages': []}

    for case_id in case_ids:
        try:
            from collections_engine.models import CollectionCase
            case = CollectionCase.objects.select_related('customer').get(id=case_id)

            # Use preferred channel if not specified
            send_channel = channel or case.customer.preferred_contact
            if send_channel not in ['whatsapp', 'sms', 'email']:
                send_channel = 'whatsapp'

            result = generate_message(
                case_id=case_id,
                channel=send_channel,
                outcome=outcome,
            )

            if result['success']:
                results['success'] += 1
            else:
                results['failed'] += 1

            results['messages'].append({
                'case_id': case_id,
                'success': result['success'],
                'channel': send_channel,
            })

        except Exception as e:
            results['failed'] += 1
            results['messages'].append({
                'case_id': case_id,
                'success': False,
                'error': str(e),
            })

    return results
