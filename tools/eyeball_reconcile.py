"""Import a confirmed cumulative project reading without ever replenishing the budget."""
import argparse
import time
from decimal import Decimal
from worker.intelligence import default_path, transaction, settings, totals, MAX_USD_MICRO, ROUNDING, RESERVE

def reconcile(path, project, requests, inputs, outputs, balance):
    if not path.is_file():
        raise ValueError('Missing owner ledger')
    amount = int(Decimal(balance)*1_000_000)
    if min(requests, inputs, outputs, amount)<0:
        raise ValueError('Invalid snapshot')
    with transaction(path) as db:
        s=settings(db)
        if project!=s['project']:
            raise ValueError('Different project')
        row=db.execute('SELECT * FROM project_readings ORDER BY at DESC LIMIT 1').fetchone()
        if row is None or requests < row['requests'] or inputs+outputs < row['tokens']:
            raise ValueError('Use cumulative range starting December 1, 2026 UTC')
        count, held, _=totals(db)
        local=db.execute("SELECT coalesce(sum(input+output),0) FROM calls WHERE provider='OpenAI'").fetchone()[0]
        diff=(requests-row['baseline_requests']-count,inputs+outputs-row['baseline_tokens']-local)
        # A balance reduction can only tighten the existing ceiling. Never top up on renewal.
        ceiling=min(s['credit'],MAX_USD_MICRO,amount)
        now=time.time()
        db.execute('INSERT INTO project_readings VALUES (?,?,?,?,?)',
                   (now,requests,inputs+outputs,row['baseline_requests'],row['baseline_tokens']))
        db.execute('UPDATE settings SET credit=?,verified=?',(ceiling,now))
        if ceiling < held+ROUNDING+RESERVE or now>=s['expiry']-120:
            db.execute('UPDATE settings SET hosted_on=0')
        return diff

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('requests','inputs','outputs'):
        parser.add_argument('--'+name,type=int,required=True)
    parser.add_argument('--balance',required=True)
    parser.add_argument('--project',required=True)
    delta=reconcile(default_path(),**vars(parser.parse_args()))
    print('Posted minus expected calls and tokens',*delta)
