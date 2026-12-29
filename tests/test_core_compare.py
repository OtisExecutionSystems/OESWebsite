import time
from oes_core_launcher.intelligence import comparison
from worker.intelligence import provision, change, transaction, settings


def test_private_question_never_reserved(tmp_path):
    path = tmp_path/'missing'
    assert comparison(path, 11434, 'OpenAI', '', 'My account number is 123')[1] == 'Privacy gate'
    assert not path.exists()


def test_missing_ledger_never_provisioned(tmp_path):
    path = tmp_path/'missing'
    assert comparison(path, 11434, 'OpenAI', '', 'How do solar panels work?')[1] == 'Blocked'
    assert not path.exists()


def test_comparison_honors_mode_disconnect_and_credit(tmp_path):
    for mode, connected, credit in [('Ollama', 1, 120000000), ('Hybrid', 0, 120000000), ('Hybrid', 1, 0)]:
        path = tmp_path/f'{mode}-{connected}'
        now = time.time()
        provision(path, 'test', credit, now + 90000, now)
        change(path, mode=mode, hosted_on=connected)
        assert comparison(path, 11434, 'OpenAI', '', 'Why is the sky blue?')[1] == 'Blocked or unavailable'
        with transaction(path) as db:
            assert db.execute('SELECT count(*) FROM calls').fetchone()[0] == 0
            assert settings(db)['mode'] == mode
