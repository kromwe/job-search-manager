#!/usr/bin/env python3
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import subprocess, sys, os, signal, threading, queue, json, webbrowser
from pathlib import Path
import search_jobs as engine
import tracking
ROOT=Path(__file__).resolve().parent
class App:
    def __init__(self,root):
        self.root=root; root.title('Job Search Manager Public Edition 1.0.0'); root.geometry('850x700'); self.proc=None; self.events=queue.Queue(); self.run=None
        engine.DATA.mkdir(parents=True,exist_ok=True); self.server,self.tracker_url=tracking.start(engine.DATA,engine.REPORTS); os.environ["JOBSEARCH_TRACKER_URL"]=self.tracker_url; self.settings=engine.DATA/'settings.json'
        try: saved=json.loads(self.settings.read_text())
        except Exception:saved={}
        self.cats={c:tk.BooleanVar(value=c in saved.get('categories',engine.CATEGORIES)) for c in engine.CATEGORIES}; self.sites={s:tk.BooleanVar(value=s in saved.get('sites',engine.DEFAULT_SITES)) for s in engine.SITES}; self.days=tk.StringVar(value=str(saved.get('days',7))); self.results=tk.StringVar(value=str(saved.get('results',100))); self.salary=tk.StringVar(value=str(saved.get('salary',0))); self.score=tk.StringVar(value=str(saved.get('score',80))); self.all=tk.BooleanVar(value=saved.get('all',False)); self.ai=tk.BooleanVar(value=saved.get('ai',True)); self.auto=tk.BooleanVar(value=saved.get('auto',True))
        self.resume_file=tk.StringVar(value=saved.get('resume_file') or '')
        f=ttk.Frame(root,padding=18); f.pack(fill='both',expand=True); ttk.Label(f,text='Find your next job',font=('Helvetica',24,'bold')).pack(anchor='w'); ttk.Label(f,text='US remote · Permanent full-time prioritized').pack(anchor='w',pady=(0,12)); cats=ttk.LabelFrame(f,text='Job categories',padding=10); cats.pack(fill='x');
        for i,(c,v) in enumerate(self.cats.items()):ttk.Checkbutton(cats,text=c,variable=v).grid(row=i//3,column=i%3,sticky='w',padx=8,pady=4)
        self.state=tk.StringVar(value=saved.get("state", "")); sf=ttk.Frame(f);sf.pack(fill="x");ttk.Label(sf,text="US state (full name, optional)").pack(side="left");ttk.Entry(sf,textvariable=self.state).pack(side="left",fill="x",expand=True)
        rf=ttk.Frame(f);rf.pack(fill='x',pady=5);ttk.Label(rf,text='Résumé PDF').pack(side='left');ttk.Entry(rf,textvariable=self.resume_file).pack(side='left',fill='x',expand=True,padx=5);ttk.Button(rf,text='Choose',command=self.choose_resume).pack(side='left')
        opts=ttk.Frame(f); opts.pack(fill='x',pady=8); ttk.Label(opts,text='Posting age (days)').pack(side='left'); ttk.Spinbox(opts,from_=1,to=90,textvariable=self.days,width=5).pack(side='left',padx=8); ttk.Checkbutton(opts,text='Include previously seen jobs',variable=self.all).pack(side='left')
        bar=ttk.Frame(f); bar.pack(fill='x',pady=6)
        for text,fn in [('Find Jobs',lambda:self.start([])),('Quick Search',lambda:self.start(['--quick'])),('Advanced',self.advanced),('Resume Search',lambda:self.start(['--resume'])),('Stop',self.stop)]:ttk.Button(bar,text=text,command=fn).pack(side='left',padx=3)
        bar=ttk.Frame(f);bar.pack(fill='x',pady=6)
        for text,fn in [('View Results So Far',self.live),('Previous Results',self.previous),('Manage Employers',self.employers),('Re-match Saved Jobs',lambda:self.start(['--rescore']))]:ttk.Button(bar,text=text,command=fn).pack(side='left',padx=2)
        ttk.Button(f,text='Application History',command=lambda:webbrowser.open(self.tracker_url+'history')).pack(anchor='w',pady=4)
        self.status=tk.StringVar(value='Ready'); ttk.Label(f,textvariable=self.status).pack(anchor='w'); self.progress=ttk.Progressbar(f,mode='indeterminate');self.progress.pack(fill='x',pady=6); self.log=tk.Text(f,height=15,wrap='word',state='disabled');self.log.pack(fill='both',expand=True); root.after(100,self.poll);root.protocol('WM_DELETE_WINDOW',self.close)
    def advanced(self):
        w=tk.Toplevel(self.root);w.title('Advanced search options');f=ttk.Frame(w,padding=15);f.pack(fill='both',expand=True)
        for i,(s,v) in enumerate(self.sites.items()):ttk.Checkbutton(f,text=s,variable=v).grid(row=i//2,column=i%2,sticky='w')
        for i,(label,v) in enumerate([('Results per query',self.results),('Minimum annual salary',self.salary),('Minimum match score',self.score)],6):ttk.Label(f,text=label).grid(row=i,column=0,sticky='w');ttk.Entry(f,textvariable=v,width=12).grid(row=i,column=1)
        ttk.Label(f,text='Local résumé matching is always enabled').grid(row=10,column=0,sticky='w');ttk.Checkbutton(f,text='Automatically open final report',variable=self.auto).grid(row=11,column=0,sticky='w');ttk.Button(f,text='Done',command=w.destroy).grid(row=12,column=0,pady=10);ttk.Button(f,text='Open data folder',command=lambda:subprocess.Popen(['/usr/bin/open',str(engine.DATA)])).grid(row=12,column=1)
    def choose_resume(self):
        path=filedialog.askopenfilename(filetypes=[('PDF résumé','*.pdf')]);
        if path:self.resume_file.set(path)
    def start(self,extra):
        if self.proc and self.proc.poll() is None:messagebox.showinfo('Search running','Stop or wait for the current search.');return
        try:
            cats=[c for c,v in self.cats.items() if v.get()];sites=[s for s,v in self.sites.items() if v.get()]; days,results,salary,score=map(int,[self.days.get(),self.results.get(),self.salary.get(),self.score.get()])
            if not (cats and sites and days>0 and results>0 and salary>=0 and 0<=score<=100): raise ValueError('Invalid search settings')
        except Exception:messagebox.showerror('Settings','Select categories and providers and enter valid numbers.');return
        os.environ["JOBSEARCH_STATE"]=self.state.get().strip()
        if any(s not in engine.DEFAULT_SITES for s in sites) and not messagebox.askyesno('Provider permissions','Additional providers require you to verify their terms and permission for automated access. Continue only if authorized.'):
            return
        self.settings.write_text(json.dumps(dict(state=self.state.get(),categories=cats,sites=sites,days=days,results=results,salary=salary,score=score,all=self.all.get(),ai=self.ai.get(),auto=self.auto.get(),resume_file=self.resume_file.get())))
        args=['--resume-file',self.resume_file.get(),'--days',str(days),'--results',str(results),'--min-salary',str(salary),'--min-score',str(score),'--categories',*cats,'--sites',*sites]+(['--all'] if self.all.get() else [])+(['--no-ai'] if not self.ai.get() else [])+(['--no-open'] if not self.auto.get() else [])+extra
        self.run=None;self.proc=subprocess.Popen([sys.executable,'-u',str(ROOT/'search_jobs.py'),*args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,start_new_session=True);self.status.set('Searching…');self.progress.start(12)
        proc=self.proc
        def read():
            for line in proc.stdout:self.events.put(('line',line))
            self.events.put(('done',proc.wait()))
        threading.Thread(target=read,daemon=True).start()
    def poll(self):
        while True:
            try:k,v=self.events.get_nowait()
            except queue.Empty:break
            if k=='line':
                if v.startswith(('PHASE:','RESUME LOADED:','MATCH:')):self.status.set(v.strip())
                if v.startswith('Run ID:'):self.run=v.split(':',1)[1].strip()
                self.log.configure(state='normal');self.log.insert('end',v);self.log.see('end');self.log.configure(state='disabled')
            else:self.progress.stop();self.status.set('Finished' if v==0 else 'Stopped or failed — saved results can be resumed')
        self.root.after(100,self.poll)
    def stop(self):
        if self.proc and self.proc.poll() is None and messagebox.askyesno('Stop search','Stop now? Completed work is saved.'):os.killpg(self.proc.pid,signal.SIGTERM)
    def close(self):
        if self.proc and self.proc.poll() is None:
            if not messagebox.askyesno('Quit','Stop the running search and quit?'):return
            os.killpg(self.proc.pid,signal.SIGTERM)
        self.root.destroy()
    def live(self):
        if not self.run:messagebox.showinfo('Results','No current run yet.');return
        path=engine.REPORTS/self.run/'Results.html'
        if path.exists():tracking.open_report(path)
        else:messagebox.showinfo('Results','The first provider snapshot is not ready yet.')
    def previous(self):
        engine.REPORTS.mkdir(exist_ok=True);webbrowser.open(self.tracker_url+'reports')
    def employers(self):
        path=engine.DATA/'job_boards.json'
        if not path.exists():path.write_text('{}')
        subprocess.Popen(['/usr/bin/open','-t',str(path)])
if __name__=='__main__':
    root=tk.Tk();App(root);root.mainloop()
