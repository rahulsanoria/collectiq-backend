"""
Transcript Analyzer Service
────────────────────────────
Flow:
  audio_url → transcribe → analyze → structured output

Today: mock transcription
Day 14: swap mock_transcribe() with aws_transcribe()
"""

import json
import logging
import random
from typing import Optional
from django.conf import settings

from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from rag.rag_service import get_llm

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# MOCK TRANSCRIPTS — realistic collections calls
# ─────────────────────────────────────────────

MOCK_TRANSCRIPTS = {
    'ptp': """
Agent: Namaste, main OTO Capital se Priya bol rahi hoon. Kya main Amit Kumar ji se baat kar sakti hoon?
Customer: Haan, main hi bol raha hoon.
Agent: Sir, aapka loan account OTO2001234 hai jisme 15 din se EMI pending hai. 3,500 rupaye due hain. Kya aap bata sakte hain payment mein koi problem hai?
Customer: Haan actually is mahine salary late aayi thi. Abhi account mein thoda kam hai.
Agent: Koi baat nahi sir, hum samajhte hain. Kya aap 5 din mein payment kar sakte hain?
Customer: Haan, 5 tarikh tak zaroor kar dunga. Promise.
Agent: Bahut accha sir. Main system mein note kar leti hoon ki aap 5 tarikh tak 3,500 rupaye denge. Kya yeh confirm hai?
Customer: Haan bilkul confirm hai.
Agent: Thank you sir. Aapko ek WhatsApp reminder bhi aayega. Koi aur help chahiye?
Customer: Nahi, bas. Thank you.
Agent: Thank you sir. Have a good day.
""",

    'hardship': """
Agent: Good morning, am I speaking with Rajesh Verma?
Customer: Yes speaking.
Agent: Sir, I'm calling from OTO Capital regarding your loan EMI which is overdue by 20 days. The amount due is 4,200 rupees.
Customer: Yes I know. I've been meaning to call you actually. I lost my job last month and I'm really struggling right now.
Agent: I'm really sorry to hear that sir. That must be very difficult. Can you tell me more about your situation?
Customer: Yes, my company shut down operations. I'm looking for a new job but it's taking time. I have a family to support and multiple loans.
Agent: I completely understand sir. OTO Capital has a hardship program for situations exactly like yours. We can offer you a moratorium of up to 3 months where you don't need to pay EMI. Interest will continue but no late fees.
Customer: That would be really helpful. How do I apply?
Agent: I'll send you the hardship application form on WhatsApp right now. You'll need to fill it and send us any documentation of your job loss like a termination letter. Our manager will review within 3 working days.
Customer: Okay that sounds good. Thank you for understanding.
Agent: Of course sir. Please don't worry. We're here to help. I'll send the form right now.
""",

    'dispute': """
Agent: Hello, namaskar. Main OTO Capital se bol raha hoon. Kya main Sunita Devi ji se baat kar sakti hoon?
Customer: Haan main hoon. Kya baat hai?
Agent: Madam, aapke account mein 12 din se EMI pending dikh rahi hai.
Customer: Yeh kya bol rahe ho? Maine 3 tarikh ko hi payment ki thi. Mere paas transaction ID bhi hai.
Agent: Oh, madam. Aap mujhe transaction ID bata sakti hain?
Customer: Haan ruko. TXN847392810. NEFT se kiya tha 3,500 rupaye.
Agent: Madam main abhi note kar rahi hoon. Yeh transaction ID TXN847392810, 3,500 rupaye, 3 tarikh ko. Main isko escalate karti hoon hamare finance team ko.
Customer: Kyunki main dobara payment nahi karungi. Mere paas proof hai.
Agent: Bilkul sahi hai madam. Aapko dobara pay nahi karna. Hum 3 working days mein verify karke aapko update karenge. Aur jab tak dispute resolve nahi hota, koi late fees nahi lagegi.
Customer: Theek hai. Jaldi karo please.
Agent: Zaroor madam. Main abhi ticket raise kar rahi hoon. Aapko SMS aayega ticket number ke saath.
""",

    'no_contact': """
Agent: Hello, is this Vikram Singh?
[Phone rings - no answer]
Agent: [Second attempt after 2 hours]
[Automated message: The number you have dialed is currently busy]
Agent: [Third attempt]
[Phone rings - no answer, goes to voicemail]
Agent: Hello Vikram ji, this is Priya calling from OTO Capital. Your EMI of 2,800 rupees is overdue. Please call us back on 1800-XXX-XXXX or pay online at pay.otocapital.in. Thank you.
""",

    'partial': """
Agent: Hello sir, OTO Capital se bol raha hoon. Deepak Yadav ji se baat ho sakti hai?
Customer: Haan main hoon.
Agent: Sir aapki EMI 18 din se overdue hai, 5,600 rupaye due hain.
Customer: Haan yaar abhi thodi problem chal rahi hai. Poora nahi de sakta abhi.
Agent: Koi baat nahi sir. Aap kitna de sakte hain abhi?
Customer: 2,500 abhi de sakta hoon. Baaki 15 din mein.
Agent: Sir, main manager se approve karwa leti hoon partial payment. 2,500 aaj aur 3,100 15 tarikh tak. Chalega?
Customer: Haan yeh ho sakta hai.
Agent: Perfect sir. Aapko payment link WhatsApp par bhej rahi hoon abhi ke liye. Aur 15 tarikh ka reminder bhi aayega.
Customer: Theek hai, thanks.
""",
}


# ─────────────────────────────────────────────
# STEP 1: TRANSCRIPTION
# ─────────────────────────────────────────────

def mock_transcribe(audio_url: str, language: str = 'hi-IN') -> dict:
    """
    Mock transcription — returns realistic collections call transcript.
    Day 14: Replace this entire function with aws_transcribe()
    """
    # Detect scenario from URL or pick random
    scenario = 'ptp'
    for key in MOCK_TRANSCRIPTS:
        if key in audio_url.lower():
            scenario = key
            break
    else:
        scenario = random.choice(list(MOCK_TRANSCRIPTS.keys()))

    transcript = MOCK_TRANSCRIPTS[scenario]

    return {
        'transcript': transcript.strip(),
        'language': language,
        'confidence': round(random.uniform(0.88, 0.97), 2),
        'duration_seconds': random.randint(120, 480),
        'source': 'mock',  # Day 14: will be 'aws_transcribe'
    }


def aws_transcribe(audio_url: str, language: str = 'hi-IN') -> dict:
    """
    REAL AWS Transcribe — plug in on Day 14
    Uncomment and configure when AWS is ready.
    """
    # import boto3
    # import time
    # import uuid
    #
    # client = boto3.client('transcribe', region_name='ap-south-1')
    # job_name = f"collectiq-{uuid.uuid4()}"
    #
    # client.start_transcription_job(
    #     TranscriptionJobName=job_name,
    #     Media={'MediaFileUri': audio_url},
    #     MediaFormat='mp3',
    #     LanguageCode=language,
    #     Settings={'ShowSpeakerLabels': True, 'MaxSpeakerLabels': 2}
    # )
    #
    # # Poll for completion
    # while True:
    #     result = client.get_transcription_job(TranscriptionJobName=job_name)
    #     status = result['TranscriptionJob']['TranscriptionJobStatus']
    #     if status == 'COMPLETED':
    #         transcript_url = result['TranscriptionJob']['Transcript']['TranscriptFileUri']
    #         # fetch and return transcript
    #         break
    #     elif status == 'FAILED':
    #         raise Exception("Transcription failed")
    #     time.sleep(5)

    raise NotImplementedError("AWS Transcribe not configured yet. Use mock_transcribe().")


# ─────────────────────────────────────────────
# STEP 2: ANALYZE TRANSCRIPT
# ─────────────────────────────────────────────

def analyze_transcript(transcript: str) -> dict:
    """
    Use LLM to extract structured information from transcript.
    Returns: summary, outcome, sentiment, compliance_flag, key_points
    """
    llm = get_llm()

    prompt = PromptTemplate(
        input_variables=["transcript"],
        template="""You are an expert collections call analyzer for OTO Capital, an Indian two-wheeler lending company.

Analyze this collections call transcript and return a JSON response.

IMPORTANT DEFINITIONS:
- PTP = Promise to Pay (customer commits to pay by specific date)
- Hardship = customer has genuine financial difficulty (job loss, medical etc)
- Dispute = customer claims they already paid or disputes the amount
- No Contact = could not reach customer
- Partial = customer agrees to pay partial amount now

Transcript:
{transcript}

Return ONLY a valid JSON object with exactly these fields:
{{
    "outcome": "ptp|hardship|dispute|no_contact|partial",
    "summary": "2-3 sentence summary of the call",
    "sentiment": "positive|neutral|negative|hostile",
    "sentiment_score": 0.0,
    "ptp_date": "DD/MM/YYYY or null",
    "ptp_amount": 0,
    "key_points": ["point 1", "point 2", "point 3"],
    "compliance_flag": false,
    "compliance_note": "any compliance issue or empty string",
    "language_detected": "hindi|english|mixed|telugu|tamil"
}}

JSON only, no explanation:"""
    )

    chain = prompt | llm | StrOutputParser()
    raw_response = chain.invoke({"transcript": transcript})

    # Parse JSON response
    try:
        # Clean response — remove markdown code blocks if present
        cleaned = raw_response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```")[1]
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]
        cleaned = cleaned.strip()

        result = json.loads(cleaned)
        return {'success': True, 'analysis': result}

    except json.JSONDecodeError as e:
        logger.error(f"JSON parse error: {e}\nRaw: {raw_response}")
        # Fallback — extract what we can
        return {
            'success': False,
            'error': 'Could not parse LLM response as JSON',
            'raw_response': raw_response,
        }


# ─────────────────────────────────────────────
# STEP 3: FULL PIPELINE
# ─────────────────────────────────────────────

def process_call(call_log_id: int) -> dict:
    """
    Full pipeline:
    CallLog → transcribe → analyze → update CallLog
    """
    from collections_engine.models import CallLog

    try:
        call = CallLog.objects.select_related('case__customer').get(id=call_log_id)

        # 1. Transcribe
        language = call.case.customer.preferred_language
        lang_code = {
            'hindi': 'hi-IN',
            'english': 'en-IN',
            'telugu': 'te-IN',
            'tamil': 'ta-IN',
            'marathi': 'mr-IN',
        }.get(language, 'hi-IN')

        transcription = mock_transcribe(
            audio_url=call.recording_url,
            language=lang_code,
        )
        transcript_text = transcription['transcript']

        # 2. Analyze transcript
        analysis_result = analyze_transcript(transcript_text)

        if not analysis_result['success']:
            return {
                'success': False,
                'error': analysis_result.get('error'),
                'call_id': call_log_id,
            }

        analysis = analysis_result['analysis']

        # 3. Update CallLog with AI results
        call.transcript = transcript_text
        call.ai_summary = analysis.get('summary', '')
        call.ai_outcome = analysis.get('outcome', '')
        sentiment = analysis.get('sentiment', 'neutral')
        sentiment_scores = {'positive': 0.8, 'neutral': 0.5, 'negative': 0.3, 'hostile': 0.1}
        call.ai_sentiment = sentiment
        call.ai_sentiment_score = sentiment_scores.get(sentiment, 0.5)

        call.ai_compliance_flag = analysis.get('compliance_flag', False)

        # Update PTP details if outcome is PTP
        if analysis.get('outcome') == 'ptp' and analysis.get('ptp_amount'):
            call.ptp_amount = analysis.get('ptp_amount', 0)

        call.save()

        # 4. Update case status
        outcome = analysis.get('outcome', '')
        case = call.case
        if outcome in ['ptp', 'partial']:
            case.status = 'in_progress'
        elif outcome == 'hardship':
            case.status = 'in_progress'
        elif outcome == 'dispute':
            case.status = 'escalated'
        case.save()

        return {
            'success': True,
            'call_id': call_log_id,
            'transcript_length': len(transcript_text),
            'outcome': outcome,
            'summary': analysis.get('summary'),
            'sentiment': analysis.get('sentiment'),
            'sentiment_score': analysis.get('sentiment_score'),
            'key_points': analysis.get('key_points', []),
            'compliance_flag': analysis.get('compliance_flag', False),
            'language': transcription['language'],
            'confidence': transcription['confidence'],
        }

    except CallLog.DoesNotExist:
        return {'success': False, 'error': f'CallLog {call_log_id} not found'}
    except Exception as e:
        logger.error(f"process_call error: {e}")
        return {'success': False, 'error': str(e)}