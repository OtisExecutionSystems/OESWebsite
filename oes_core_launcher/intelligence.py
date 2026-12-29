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
    return '—' if micro is None else f'${micro / 1e6:.7f}'


def installed_models(port):
    import json
    from urllib.request import ProxyHandler, build_opener
    from chat.providers import NoRedirect
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(f'http://127.0.0.1:{port}/api/tags', timeout=4) as response:
        models = json.loads(response.read(1024 * 1024))['models']
    return sorted(m['name'] for m in models if m.get('name') and
                  not m.get('remote_host') and not m['name'].endswith('-cloud'))


def comparison(path, port, provider, model, question):
    from worker.intelligence import RoutedProvider, public_payload, Blocked
    messages = [dict(role='system', content='Answer briefly and accurately.'),
                dict(role='user', content=question)]
    try:
        messages = public_payload(messages)
    except Blocked:
        if provider == 'OpenAI':
            return 'Local only. Choose a public example to compare both models.', 'Privacy gate'
    if not path.is_file():
        return 'Usage ledger unavailable.', 'Blocked'
    if provider == 'Ollama' and model not in installed_models(port):
        return 'Select an installed local model and reconnect.', 'Unavailable'
    engine = RoutedProvider(path=path, port=port, public_only=False, comparison=provider,
                            comparison_model=model if provider == 'Ollama' else None)
    try:
        answer = ''.join(e.data['text'] for e in engine.stream(messages) if e.kind == 'delta')
    except Blocked:
        return 'Check routing, connection and budget on Usage & routing.', 'Blocked or unavailable'
    call = engine.calls[-1]
    assert call['provider'] == provider
    speed = call['output'] / call['elapsed'] if call['output'] and call['elapsed'] else 0
    return answer, (f"First {seconds(call.get('first_content_s'))}   ·   Total {seconds(call['elapsed'])}   ·   "
                    f"{speed:.1f} tok/s\n{call['input']} in   /   {call['output']} out   ·   "
                    f"{usd(call['cost'])} estimated   ·   {call['reason']}")


class Intelligence(ttk.Frame):
    def __init__(self, parent, port=11434):
        super().__init__(parent, padding=8)
        self.path = default_path()
        self.port = port
        self.results = queue.Queue()
        self.status, self.epoch, self.cards, self.metrics = {}, {}, {}, {}
        self.mode, self.balance, self.limits = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.summary, self.report, self.release = tk.StringVar(), tk.StringVar(), tk.StringVar()
        self.model = tk.StringVar(value='llama3.2:latest')
        self.pending = set()
        bar = ttk.Frame(self)
        bar.pack(fill='x')
        ttk.Label(bar, text='Routing').pack(side='left')
        selector = ttk.Combobox(bar, values=MODES, state='readonly', textvariable=self.mode, width=10)
        selector.pack(side='left', padx=6)
        selector.bind('<<ComboboxSelected>>', self.route)
        ttk.Label(bar, textvariable=self.release).pack(side='left')
        ttk.Label(self, textvariable=self.balance, font=('Segoe UI', 10, 'bold')).pack(anchor='w', pady=4)
        tabs = self.pages = ttk.Notebook(self)
        tabs.pack(fill='both', expand=True)
        panel, usage = ttk.Frame(tabs, padding=6), ttk.Frame(tabs, padding=6)
        tabs.add(panel, text='Compare models')
        tabs.add(usage, text='Usage & routing')
        prompt = ttk.Frame(panel)
        prompt.pack(fill='x')
        examples = ('Why is the sky blue?', 'What does OES build?', 'Why do ears pop during airplane takeoff?',
                    'How do solar panels work?', 'Explain machine learning in simple terms')
        self.question = ttk.Combobox(prompt, values=examples)
        self.question.current(0)
        self.compare = ttk.Button(prompt, text='Compare', command=self.run_comparison)
        self.compare.pack(side='right', padx=4)
        self.question.pack(side='left', fill='x', expand=True)
        self.question.bind('<Return>', lambda _: self.run_comparison())
        ttk.Label(panel, text='Public questions only for OpenAI. Other prompts stay local. Model selection applies to comparisons only.').pack(anchor='w', pady=3)
        pair = ttk.Frame(panel)
        pair.pack(fill='both', expand=True)
        pair.rowconfigure(0, weight=1)
        for col, provider in enumerate(('Ollama', 'OpenAI')):
            pair.columnconfigure(col, weight=1, uniform='pair')
            box = ttk.LabelFrame(pair, text=provider, padding=5)
            box.grid(column=col, row=0, sticky='nsew', padx=3)
            self.epoch[provider] = 0
            self.status[provider] = tk.StringVar(value='Checking…')
            header = ttk.Frame(box)
            header.pack(fill='x')
            ttk.Label(header, textvariable=self.status[provider]).pack(side='right')
            if not col:
                self.models = ttk.Combobox(header, textvariable=self.model, state='readonly', width=26)
                self.models.pack(side='left', expand=True, fill='x')
                self.models.bind('<<ComboboxSelected>>', self.reset_local)
            else:
                ttk.Label(header, text=MODEL, font=('Segoe UI', 10, 'bold')).pack(side='left')
            controls = ttk.Frame(box)
            controls.pack(fill='x', pady=4)
            for action in ('Connect', 'Reconnect', 'Disconnect', 'Test connection'):
                ttk.Button(controls, width=0, text=action, command=lambda p=provider,a=action:self.act(p,a)).pack(
                    side='left', expand=True, fill='x', padx=1)
            self.metrics[provider] = tk.StringVar(value='Ready for a question')
            ttk.Label(box, textvariable=self.metrics[provider]).pack(side='bottom', anchor='w', pady=3)
            from tkinter.scrolledtext import ScrolledText
            card = ScrolledText(box, height=3, width=15, wrap='word', padx=10, pady=8,
                                font=('Segoe UI', 11), state='disabled', relief='flat')
            card.pack(fill='both', expand=True)
            self.cards[provider] = card
        for value in (self.limits, self.summary, self.report):
            ttk.Label(usage, textvariable=value, wraplength=850).pack(anchor='w', pady=2)
        ttk.Label(usage, text='Recent dispatches · first token, service visibility and provider time · blank values unavailable').pack(anchor='w')
        cols = {'Time':72,'Provider':70,'Route':104,'State':70,'First':60,'Visible':60,'Total':60,'In':48,'Out':48,'tok/s':56,'Est. USD':92}
        self.rows=ttk.Treeview(usage, columns=list(cols), show='headings', height=7)
        for name,width in cols.items():
            self.rows.heading(name,text=name)
            self.rows.column(name,width=width,minwidth=width,anchor='center')
        scroll = ttk.Scrollbar(usage, orient='horizontal', command=self.rows.xview)
        self.rows.configure(xscrollcommand=scroll.set)
        scroll.pack(side='bottom', fill='x')
        self.rows.pack(fill='both', expand=True)
        self.poll()
        self.refresh()
        for name in self.status:
            self.act(name, 'Test connection')

    def diagnostics(self):
        return '\n'.join(v.get() for v in (self.release, self.balance, self.limits, self.summary, self.report))

    def route(self, event):
        if self.path.is_file():
            change(self.path, mode=self.mode.get())

    def display(self, name, text, metrics):
        card = self.cards[name]
        card.configure(state='normal')
        card.delete('1.0', 'end')
        card.insert('1.0', text)
        card.configure(state='disabled')
        self.metrics[name].set(metrics)

    def reset_local(self, event):
        self.display('Ollama', '', 'Ready for a question')

    def run_comparison(self):
        question = self.question.get().strip()
        if self.pending or not question:
            return
        if len(question) > 240:
            for p in self.cards:
                self.display(p, 'Use a question of up to 240 characters.', 'No request sent')
            return
        model = self.model.get()
        self.pending = set(self.cards)
        for widget in (self.compare, self.models, self.question):
            widget.state(['disabled'])
        def run(name):
            try:
                result = comparison(self.path, self.port, name, model, question)
            except Exception:
                result = ('Check the connection and try again.', 'Unavailable')
            self.results.put(('answer', name, result))
        for name in self.cards:
            self.display(name, '', 'Waiting for provider…')
            threading.Thread(target=run, args=(name,), daemon=True).start()

    def act(self, provider, action):
        self.epoch[provider] += 1
        epoch = self.epoch[provider]
        key = 'hosted_on' if provider == 'OpenAI' else 'local_on'
        if action == 'Disconnect':
            if self.path.is_file():
                change(self.path, **{key:0})
            self.status[provider].set('Disconnected')
            return
        self.status[provider].set('Checking…')
        def check():
            names, ok = [], False
            try:
                if provider == 'Ollama':
                    names = installed_models(self.port)
                if self.path.is_file():
                    connect(self.path, provider, self.port)
                    ok = True
            except Exception:
                pass
            self.results.put((provider,epoch,action,key,ok,names))
        threading.Thread(target=check,daemon=True).start()

    def poll(self):
        while not self.results.empty():
            event = self.results.get()
            if event[0] == 'answer':
                _, name, result = event
                self.display(name, *result)
                self.pending.discard(name)
                if not self.pending:
                    for widget in (self.compare, self.models, self.question):
                        widget.state(['!disabled'])
                continue
            p,epoch,a,k,ok,names=event
            if self.epoch[p] != epoch:
                continue
            if p == 'Ollama':
                self.models.configure(values=names)
                if names and self.model.get() not in names and not self.pending:
                    self.models.current(0)
                    self.reset_local(None)
            if not self.path.is_file():
                self.status[p].set('No ledger')
                continue
            try:
                if a != 'Test connection' and ok:
                    change(self.path, **{k:1})
                with transaction(self.path) as db:
                    enabled = settings(db)[k]
                self.status[p].set(('Connected' if enabled else 'Available · disconnected') if ok else 'Unavailable')
            except Exception:
                self.status[p].set('Ledger unavailable')
        self.after(120,self.poll)

    def refresh(self):
        try:
            if not self.path.is_file():
                raise FileNotFoundError()
            with transaction(self.path) as db:
                s=settings(db)
                count,held,spent=totals(db)
                usage=db.execute('SELECT provider, sum(input), sum(output) FROM calls GROUP BY provider').fetchall()
                posted = None
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='project_readings' AND type='table'").fetchone():
                    posted = db.execute('SELECT * FROM project_readings ORDER BY at DESC LIMIT 1').fetchone()
                rows=db.execute('SELECT * FROM calls ORDER BY id DESC LIMIT 12').fetchall()
            date=lambda x:datetime.fromtimestamp(x).strftime('%b %d %Y %H:%M')
            self.mode.set(s['mode'])
            self.summary.set('   |   '.join(f'{p}   {i or 0:,} in / {o or 0:,} out' for p,i,o in usage)
                             + f"   |   Verified allocation {usd(s['credit'])} on {date(s['verified'])}")
            gate='Enabled' if allowed(s,count,held,time.time()) else 'Blocked'
            if posted:
                hosted_tokens = next(((i or 0)+(o or 0) for p,i,o in usage if p=='OpenAI'),0)
                gap = hosted_tokens - (posted['tokens']-posted['baseline_tokens'])
                requests = count - (posted['requests']-posted['baseline_requests'])
                self.report.set(f"Project snapshot {date(posted['at'])}   |   {posted['requests']} calls / {posted['tokens']:,} tokens   |   local minus posted change   {requests:+} calls / {gap:+,} tokens")
            from .service import read_status
            status = read_status()
            route = 'OpenAI primary for eligible turns' if gate=='Enabled' and s['mode']!='Ollama' else 'local only'
            self.release.set(f'Service {status.worker} · Relay {status.relay} · {route}')
            self.balance.set(f"Est. remaining {usd(max(0,s['credit']-held-ROUNDING))}   ·   expires {date(s['expiry'])}   ·   hosted {gate}")
            self.limits.set(f"{count} hosted calls  |  receipts {usd(spent)}  |  unresolved {usd(held-spent)}  |  {MAX_PER_MINUTE}/min  |  project totals are snapshots")
            if getattr(self, '_recent', None) == rows:
                return
            self._recent = rows
            self.rows.delete(*self.rows.get_children())
            for r in rows:
                speed=f"{r['output']/r['elapsed']:.1f}" if r['output'] and r['elapsed'] else '—'
                self.rows.insert('', 'end',values=(datetime.fromtimestamp(r['at']).strftime('%H:%M:%S'),
                    r['provider'],r['reason'],r['state'],seconds(r['first']),seconds(r['visible']),
                    seconds(r['elapsed']),r['input'] or '—',r['output'] or '—',speed,usd(r['cost'])))
        except Exception:
            self.balance.set('Usage unavailable · check the local ledger')
        finally:
            self.after(1200,self.refresh)


if __name__=='__main__':
    root=tk.Tk()
    root.title('OES Core · Eyeball Intelligence')
    root.geometry('1080x720')
    Intelligence(root).pack(fill='both',expand=True)
    root.protocol('WM_DELETE_WINDOW', root.destroy)
    root.mainloop()
