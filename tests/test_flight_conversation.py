from chat.service import ChatService


def test_scoped_prototype_after_flight_discussion():
    history = []
    for q in ['How tall is the sky on Earth?', 'Why do ears pop during airplane takeoff?',
              'Why does that affect toothaches?']:
        history.extend([dict(role='user', content=q), dict(role='assistant', content='Earlier explanation')])
    for question in ('Can OES engineer an app to help with toothaches?',
                     'Can OES enginer an app for toothachs?', 'Could OES build an app for that?'):
        events = list(ChatService(None).stream(question, history, {}))
        assert events[-1].kind == 'done'
        text = ''.join(e.data['text'] for e in events if e.kind == 'delta')
        for phrase in ('could prototype', 'takeoff', 'dentist', 'fictional', 'not diagnose'):
            assert phrase in text

