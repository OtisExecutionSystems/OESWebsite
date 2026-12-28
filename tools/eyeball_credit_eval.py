"""One manual regression pass with reviewed questions only. No visitor data."""
from worker.intelligence import RoutedProvider, public_payload, default_path, transaction, settings
import json

CASES = [
    ('greeting','Hello Eyeball'),
    ('onboarding','How do I get started with ChaseINGreen?'),
    ('Spanish','¿Qué es ChaseINGreen?'),
    ('French','Explique Sportfolio'),
    ('reasoning','We have 36 bookings and 4 instructors. Each instructor handles 3 bookings per hour. How many hours are needed? Explain in one sentence.'),
    ('planning','Plan a two-week pilot for a bike rental shop to reduce double bookings. Include a low-cost baseline, a decision rule, and one privacy safeguard.'),
    ('context','What is paper trading?', 'Give me an example'),
    ('comparison','Compare machine learning and deep learning'),
]

def main():
    path = default_path()
    if not path.is_file():
        raise RuntimeError('No ledger')
    with transaction(path) as db:
        if settings(db)['mode'] != 'Hybrid':
            raise RuntimeError('Comparison requires hybrid routing')
    for label, question, *follow in CASES:
        messages = [dict(role='system',content=''),dict(role='user',content=question)]
        for q in follow:
            messages.extend([dict(role='assistant',content=''),dict(role='user',content=q)])
        payload = public_payload(messages)
        for name in ('OpenAI','Ollama'):
            engine = RoutedProvider(public_only=False,comparison=name)
            answer = ''.join(e.data['text'] for e in engine.stream(payload) if e.kind=='delta')
            row = engine.calls[-1]
            if row['provider']!=name or row['state']!='complete':
                raise RuntimeError('Comparison interrupted')
            print(json.dumps(dict(case=label,answer=answer,**row)),flush=True)

if __name__=='__main__':
    main()
