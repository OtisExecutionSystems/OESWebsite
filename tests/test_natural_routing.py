from worker.intelligence import public_request, public_payload, local_messages


def turns(*questions):
    items = [dict(role='system', content='private system')]
    for q in questions:
        if len(items)>1:
            items.append(dict(role='assistant', content='private response'))
        items.append(dict(role='user', content=q))
    return items


def test_reconstructed_followup():
    m = turns('How tall is the skyy on erth?', 'Why do eers pop durring airplain takeof?',
              'Why does that afect toothachs?')
    for n, expected in [(2,'Kármán'), (4,'middle ear'), (6,'dental')]:
        payload = public_payload(m[:n])
        assert expected in payload[0]['content']
        assert 'private system' not in str(payload) and 'private response' not in str(payload)
    assert 'cabin pressure' in payload[-1]['content']
    assert 'skyy' not in str(payload)
    assert local_messages(m)[-1] == payload[-1]
    assert 'private system' in local_messages(m)[0]['content']


def test_fail_closed():
    for q in ['Why does my tooth hurt during flight?', 'Why do ears pop for Kim?',
              'Why does that affect toothaches?', 'Is tooth pain from pressure?',
              'Why do ears pop on flight 123?', 'Why does the sky look blue user@example.com?']:
        assert not public_request(turns(q))
    m = turns('My ears popped during a flight', 'Why does that affect toothaches?')
    assert not public_request(m)
    assert local_messages(m) is m


def test_free_word_order():
    assert public_request(turns('I was wondering, how high does the atmosphere actually go?'))
    assert public_request(turns('During takeoff why do ears pop?'))
    assert public_request(turns('What makes the sky look blue during the day?'))

