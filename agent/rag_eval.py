"""
RAG Evaluation Pipeline
────────────────────────
Tests RAG quality using LLM-as-judge pattern.

Flow:
  test dataset → run RAG → LLM judges answer → score → LangSmith
"""

import json
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from rag.rag_service import query_rag, get_llm


# ─────────────────────────────────────────────
# TEST DATASET
# 10 questions with expected answers
# ─────────────────────────────────────────────

TEST_CASES = [
    {
        "question": "What is a Promise to Pay (PTP)?",
        "expected": "PTP is a commitment from customer to pay on a specific date",
    },
    {
        "question": "How many days overdue before a case is escalated?",
        "expected": "escalation happens after 30 days overdue",
    },
    {
        "question": "What are the hardship program options?",
        "expected": "moratorium, EMI reduction, or extended tenure",
    },
    {
        "question": "What is the maximum waiver allowed without manager approval?",
        "expected": "5% waiver without approval, above that needs manager",
    },
    {
        "question": "How should agents handle disputed payments?",
        "expected": "acknowledge dispute, raise ticket, give resolution timeline",
    },
    {
        "question": "What is the minimum number of call attempts before marking no contact?",
        "expected": "3 attempts before marking as no contact",
    },
    {
        "question": "Can customers request a moratorium?",
        "expected": "yes, customers facing hardship can request moratorium up to 3 months",
    },
    {
        "question": "What information must be captured after every call?",
        "expected": "outcome, next action, PTP date if applicable, customer sentiment",
    },
    {
        "question": "What languages should agents be able to communicate in?",
        "expected": "Hindi, English, and regional language of customer",
    },
    {
        "question": "What is the bucket classification for 1-30 days overdue?",
        "expected": "early bucket or bucket 1",
    },
]


# ─────────────────────────────────────────────
# LLM AS JUDGE
# ─────────────────────────────────────────────

def judge_answer(question: str, expected: str, actual: str) -> dict:
    """
    Use LLM to judge if the RAG answer is correct.
    Returns score 0-1 and reasoning.
    """
    llm = get_llm()

    prompt = PromptTemplate(
        input_variables=['question', 'expected', 'actual'],
        template="""You are evaluating a RAG system's answer quality.

Question: {question}
Expected Answer (key points): {expected}
Actual Answer from RAG: {actual}

Judge if the actual answer correctly addresses the question and covers the key points.

Respond ONLY with valid JSON:
{{
    "score": 0.0,
    "correct": true,
    "reasoning": "one sentence explanation"
}}

Score guide:
1.0 = fully correct, covers all key points
0.5 = partially correct, misses some points  
0.0 = incorrect or completely off topic

JSON only:"""
    )

    chain = prompt | llm | StrOutputParser()

    try:
        raw = chain.invoke({
            'question': question,
            'expected': expected,
            'actual': actual,
        })

        cleaned = raw.strip()
        if '```' in cleaned:
            cleaned = cleaned.split('```')[1]
            if cleaned.startswith('json'):
                cleaned = cleaned[4:]
        cleaned = cleaned.strip()
        if not cleaned.endswith('}'):
            cleaned += '}'

        result = json.loads(cleaned)
        return {
            'score': float(result.get('score', 0)),
            'correct': bool(result.get('correct', False)),
            'reasoning': result.get('reasoning', ''),
        }
    except Exception as e:
        return {'score': 0.0, 'correct': False, 'reasoning': f'Judge error: {str(e)}'}


# ─────────────────────────────────────────────
# RUN EVALUATION
# ─────────────────────────────────────────────

def run_evaluation() -> dict:
    """
    Run full RAG evaluation on test dataset.
    Returns scores, pass/fail per question, overall accuracy.
    """
    results = []
    total_score = 0

    print(f"\n{'='*60}")
    print(f"Running RAG Evaluation — {len(TEST_CASES)} test cases")
    print(f"{'='*60}\n")

    for i, test in enumerate(TEST_CASES):
        print(f"[{i+1}/{len(TEST_CASES)}] {test['question'][:50]}...")

        # Run RAG
        rag_result = query_rag(test['question'])
        actual_answer = rag_result.get('answer', 'No answer')

        # Judge answer
        judgment = judge_answer(
            question=test['question'],
            expected=test['expected'],
            actual=actual_answer,
        )

        score = judgment['score']
        total_score += score

        result = {
            'question': test['question'],
            'expected': test['expected'],
            'actual': actual_answer[:200],
            'score': score,
            'correct': judgment['correct'],
            'reasoning': judgment['reasoning'],
        }
        results.append(result)

        status = '✅' if judgment['correct'] else '❌'
        print(f"  {status} Score: {score} — {judgment['reasoning']}\n")

    # Summary
    accuracy = round(total_score / len(TEST_CASES) * 100, 1)
    passed = sum(1 for r in results if r['correct'])

    summary = {
        'total_cases': len(TEST_CASES),
        'passed': passed,
        'failed': len(TEST_CASES) - passed,
        'accuracy': accuracy,
        'avg_score': round(total_score / len(TEST_CASES), 2),
        'results': results,
    }

    print(f"{'='*60}")
    print(f"EVALUATION COMPLETE")
    print(f"Accuracy: {accuracy}% ({passed}/{len(TEST_CASES)} passed)")
    print(f"{'='*60}\n")

    return summary


def run_single_eval(question: str, expected: str) -> dict:
    """Run evaluation on a single question"""
    rag_result = query_rag(question)
    actual = rag_result.get('answer', 'No answer')
    judgment = judge_answer(question, expected, actual)
    return {
        'question': question,
        'actual': actual,
        'score': judgment['score'],
        'correct': judgment['correct'],
        'reasoning': judgment['reasoning'],
    }
