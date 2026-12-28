"""Local OES Core provider controls. No HTTP listener and no transcript access."""
import queue
import threading
import tkinter as tk
from tkinter import ttk
from datetime import datetime
import time
from worker.intelligence import (MODEL, MODES, MAX_PER_MINUTE, ROUNDING,
    change, connect, transaction, default_path, settings, totals, allowed)


def seconds(n):
    return '—' if n is None else f'{n:.2f}s'


def usd(micro):
    return '—' if micro is None else f'${micro / 1e6:.6f}'


class Intelligence(ttk.Frame):
    def __init__(self, parent, port=11435):
        super().__init__(parent, padding=16)
        self.path = default_path()
        self.port = port
        self.results = queue.Queue()
        self.status = {}
        self.epoch = {}
        self.mode = tk.StringVar()
        self.balance = tk.StringVar()
        self.limits = tk.StringVar()
        self.summary = tk.StringVar()
        self.report = tk.StringVar()
        title = ttk.Frame(self)
        title.pack(fill='x')
        ttk.Label(title, text='Eyeball  /  Intelligence', font=('Segoe UI', 16, 'bold')).pack(side='left')
        from .service import ServiceClient
        self.service = ServiceClient(lambda _: None)
        for label, action in [('Stop Service', self.service.stop), ('Start Service', self.service.start)]:
            ttk.Button(title, text=label, command=lambda fn=action: threading.Thread(
                target=fn, daemon=True).start()).pack(side='right', padx=4)
        selector = ttk.Combobox(title, values=MODES, state='readonly', textvariable=self.mode, width=12)
        selector.pack(side='right')
        selector.bind('<<ComboboxSelected>>', lambda _: change(self.path, mode=self.mode.get()))
        ttk.Label(title, text='Routing   ').pack(side='right')
        ttk.Label(self, textvariable=self.balance, font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=(10,2))
        ttk.Label(self, textvariable=self.limits).pack(anchor='w', pady=(0,8))
        ttk.Label(self, textvariable=self.summary).pack(anchor='w', pady=(0,6))
        ttk.Label(self,textvariable=self.report).pack(anchor='w',pady=(0,6))
        for provider, model in [('Ollama','llama3.2'), ('OpenAI',MODEL)]:
            box = ttk.LabelFrame(self, text=f'  {provider}    ·    {model}  ', padding=7)
            box.pack(fill='x',pady=3)
            self.epoch[provider] = 0
            self.status[provider] = tk.StringVar(value='Checking…')
            ttk.Label(box, textvariable=self.status[provider]).pack(side='left')
            for action in ('Test connection','Disconnect','Reconnect','Connect'):
                ttk.Button(box, text=action, command=lambda p=provider,a=action:self.act(p,a)).pack(side='right',padx=2)
        ttk.Label(self,text='Recent dispatches    /    first token · visible in service · provider total',font=('Segoe UI',10,'bold')).pack(anchor='w',pady=(10,4))
        cols = {'Time':72,'Provider':70,'Route':104,'State':70,'First':60,'Visible':60,'Total':60,'In':48,'Out':48,'tok/s':56,'Est. USD':92}
        self.rows=ttk.Treeview(self,columns=list(cols),show='headings',height=7)
        for name,width in cols.items():
            self.rows.heading(name,text=name)
            self.rows.column(name,width=width,minwidth=36,anchor='center')
        self.rows.pack(fill='both',expand=True)
        self.release = tk.StringVar()
        ttk.Label(self,textvariable=self.release).pack(anchor='w')
        ttk.Label(self,text='Production uses OpenAI first for public conversations. Ollama handles private turns and fallback. OpenAI Disconnect or Ollama mode stops hosted dispatch.').pack(anchor='w')
        ttk.Label(self,text='Token rate includes network time. Blank values are unavailable. Disconnect blocks new dispatches.').pack(anchor='w',pady=5)
        self.refresh()
        for provider in self.status:
            self.act(provider,'Test connection')

    def act(self, provider, action):
        self.epoch[provider]+=1
        epoch=self.epoch[provider]
        key='hosted_on' if provider=='OpenAI' else 'local_on'
        if action=='Disconnect':
            change(self.path, **{key:0})
            self.status[provider].set('Disconnected')
            return
        self.status[provider].set('Checking…')
        def check():
            try:
                connect(self.path,provider,self.port)
                ok=True
            except Exception:
                ok=False
            self.results.put((provider,epoch,action,key,ok))
        threading.Thread(target=check,daemon=True).start()

    def refresh(self):
        try:
            while not self.results.empty():
                p,epoch,a,k,ok=self.results.get()
                if self.epoch[p]!=epoch:
                    continue
                if a!='Test connection':
                    change(self.path,**{k:int(ok)})
                with transaction(self.path) as db:
                    enabled=settings(db)[k]
                self.status[p].set(('Connected' if enabled else 'Available · disconnected') if ok else 'Unavailable')
            with transaction(self.path) as db:
                s=settings(db)
                count,held,spent=totals(db)
                usage=db.execute('SELECT provider, sum(input), sum(output) FROM calls GROUP BY provider').fetchall()
                posted = None
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='project_readings' AND type='table'").fetchone():
                    posted = db.execute('SELECT * FROM project_readings ORDER BY at DESC LIMIT 1').fetchone()
                rows=db.execute('SELECT * FROM calls ORDER BY id DESC LIMIT 12').fetchall()
            self.mode.set(s['mode'])
            self.summary.set('   |   '.join(f'{p}   {i or 0:,} in / {o or 0:,} out' for p,i,o in usage)
                             + '   |   Est. credit after local use ' + usd(max(0,s['credit']-held-ROUNDING)))
            date=lambda x:datetime.fromtimestamp(x).strftime('%b %d %H:%M')
            gate='Enabled' if allowed(s,count,held,time.time()) else 'Blocked'
            if posted:
                hosted_tokens = next(((i or 0)+(o or 0) for p,i,o in usage if p=='OpenAI'),0)
                gap = hosted_tokens - (posted['tokens']-posted['baseline_tokens'])
                requests = count - (posted['requests']-posted['baseline_requests'])
                self.report.set(f"Project snapshot {date(posted['at'])}   |   {posted['requests']} calls / {posted['tokens']:,} tokens   |   local minus posted change   {requests:+} calls / {gap:+,} tokens")
            from .service import read_status
            status = read_status()
            route = 'OpenAI primary for eligible turns' if gate=='Enabled' and s['mode']!='Ollama' else 'local only'
            self.release.set(f'Service {status.worker} · Relay {status.relay} · Configured for {route}')
            self.balance.set(f"Verified credit {usd(s['credit'])}  ·  {date(s['verified'])}  ·  expires {date(s['expiry'])}  ·  hosted {gate}")
            self.limits.set(f"{count} hosted calls  |  receipts {usd(spent)}  |  unresolved {usd(held-spent)}  |  {MAX_PER_MINUTE}/min  |  project totals are snapshots")
            self.rows.delete(*self.rows.get_children())
            for r in rows:
                speed=f"{r['output']/r['elapsed']:.1f}" if r['output'] and r['elapsed'] else '—'
                self.rows.insert('', 'end',values=(datetime.fromtimestamp(r['at']).strftime('%H:%M:%S'),
                    r['provider'],r['reason'],r['state'],seconds(r['first']),seconds(r['visible']),
                    seconds(r['elapsed']),r['input'] or '—',r['output'] or '—',speed,usd(r['cost'])))
        except Exception:
            self.balance.set('Ledger unavailable · hosted inference blocked')
        self.after(1200,self.refresh)


if __name__=='__main__':
    root=tk.Tk()
    root.title('OES Core · Eyeball Intelligence')
    root.geometry('1080x720')
    Intelligence(root).pack(fill='both',expand=True)
    root.protocol('WM_DELETE_WINDOW', root.destroy)
    root.mainloop()
