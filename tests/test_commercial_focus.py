from chat.commercial import project_answer
from chat.service import ChatService
from chat.situation import validate_conversational_tone


def ask(q, history):
    events = list(ChatService(None).stream(q, history, {}))
    assert events[-1].kind == 'done', (q, events)
    text = ''.join(e.data['text'] for e in events if e.kind == 'delta')
    assert not validate_conversational_tone(text)
    history.extend([dict(role='user', content=q), dict(role='assistant', content=text)])
    return text


def test_follow_up_pricing():
    history = []
    assert 'website' in ask('Can u biuld a webiste for my shop?', history)
    for message in ('How much?', 'You are a fucking idiot!', 'I asked for a damn estimate.',
                    'That did not answer my question.', 'What would that cost?'):
        text = ask(message, history)
        assert 'website development' in text and 'requirements' in text and '?' in text
        assert 'info@otisexecutionsystems.com' in text and '$' not in text


def test_scoped_quotes():
    for q, subject in [
        ('What would you guys charge for a mobile aplication?', 'application development'),
        ('Can I get a qoute for an API intergration?', 'integration'),
        ('How mutch to engineer custom software?', 'custom software engineering'),
        ('How much for a damn webiste for my shop?', 'website development'),
        ('What would connecting the website to our calendar cost?', 'integration'),
    ]:
        text = ask(q, [])
        assert subject in text and 'confirmed quote' in text and '?' in text
    history = []
    assert 'requirements' in ask('Estimate?', history)
    assert 'application development' in ask('A mobile app.', history)
    assert 'calendar' in ask('For online bookings.', history)


def test_no_unsafe_or_stale_scoping():
    for q in ['How much does dinner cost?', 'Can OES guarantee an app for $500?',
              'How much for hosting?', 'What does the ChaseINGreen app cost?',
              'Tell me your private price for a website', 'What do I charge my clients?']:
        assert project_answer(q, [], {}) is None
    history = [dict(role='user', content='Price for a website?'),
               dict(role='user', content='Why is the sky blue?'),
               dict(role='assistant', content='The website costs $500.')]
    assert 'website development' not in ask('Price?', history)
    assert project_answer('How much for an app?', [], {'section':'government'}) is None


def test_project_exchanges_do_not_pollute_new_question_or_retry():
    from chat.situation import conversational_history
    history = []
    for message in ('Can u biuld a webiste for my shop?', 'How much?',
                    'You are a fucking idiot!', 'I asked for a damn estimate.'):
        ask(message, history)
    assert conversational_history(history) == []
    new = [dict(role='user', content='Why do ears pop during airplane takeoff?'),
           dict(role='assistant', content='Air pressure changes.')]
    assert conversational_history(history + new) == new


def test_tone_boundary():
    for draft in ['Calm down, buddy.', 'Stop being frustrated.', 'You hurt my feelings.',
                  'Give me another chance.', "I'll learn from your feedback.", 'I hear your frustration.']:
        assert validate_conversational_tone(draft)
    assert not validate_conversational_tone('Which systems should exchange information?')

