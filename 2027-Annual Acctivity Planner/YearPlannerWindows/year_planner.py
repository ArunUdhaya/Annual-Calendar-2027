"""
Year Planner - Windows desktop calendar and work scheduler.
Python 3.10+ | Tkinter + SQLite (no mandatory third-party packages)
"""
import os, sys, sqlite3, calendar, json, threading
from pathlib import Path
from datetime import datetime, date, timedelta
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

APP_NAME = "Year Planner"
DEFAULT_YEAR = 2027
DB_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "YearPlanner"
DB_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DB_DIR / "year_planner.sqlite3"
CATEGORIES = ["Work", "Teaching", "Research", "Meeting", "Personal", "Deadline", "Other"]

def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_date TEXT NOT NULL, title TEXT NOT NULL, event_time TEXT,
            category TEXT NOT NULL DEFAULT 'Work', notes TEXT DEFAULT '',
            reminder_minutes INTEGER DEFAULT 0, reminder_sent INTEGER DEFAULT 0,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        )""")
        con.execute("CREATE INDEX IF NOT EXISTS idx_events_date ON events(event_date)")
        con.execute("CREATE INDEX IF NOT EXISTS idx_events_title ON events(title)")

def all_events(year=None, query=""):
    sql = "SELECT * FROM events WHERE 1=1"
    args = []
    if year:
        sql += " AND event_date BETWEEN ? AND ?"
        args += [f"{year}-01-01", f"{year}-12-31"]
    if query:
        sql += " AND (title LIKE ? OR notes LIKE ? OR category LIKE ?)"
        q = f"%{query}%"
        args += [q, q, q]
    sql += " ORDER BY event_date, CASE WHEN event_time='' THEN '99:99' ELSE event_time END, title"
    with connect() as con:
        return con.execute(sql, args).fetchall()

def event_by_id(event_id):
    with connect() as con:
        return con.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()

def save_event(data, event_id=None):
    now = datetime.now().isoformat(timespec="seconds")
    with connect() as con:
        if event_id:
            con.execute("""UPDATE events SET event_date=?, title=?, event_time=?, category=?,
                notes=?, reminder_minutes=?, reminder_sent=0, updated_at=? WHERE id=?""",
                (data["event_date"], data["title"], data["event_time"], data["category"],
                 data["notes"], data["reminder_minutes"], now, event_id))
        else:
            con.execute("""INSERT INTO events(event_date,title,event_time,category,notes,
                reminder_minutes,reminder_sent,created_at,updated_at)
                VALUES(?,?,?,?,?,?,0,?,?)""",
                (data["event_date"], data["title"], data["event_time"], data["category"],
                 data["notes"], data["reminder_minutes"], now, now))

def delete_event(event_id):
    with connect() as con:
        con.execute("DELETE FROM events WHERE id=?", (event_id,))

def notify(title, message):
    # Native Windows toast if optional package is installed; otherwise app dialog.
    try:
        from winotify import Notification, audio
        toast = Notification(app_id=APP_NAME, title=title, msg=message, duration="long")
        toast.set_audio(audio.Default, loop=False)
        toast.show()
    except Exception:
        try:
            messagebox.showinfo(title, message)
        except Exception:
            pass

class EventDialog(tk.Toplevel):
    def __init__(self, parent, selected_date, existing=None):
        super().__init__(parent)
        self.parent_app = parent
        self.result = None
        self.existing = existing
        self.title("Edit schedule" if existing else "Add schedule")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.configure(bg="#f4f6fb")
        self.geometry("440x510")
        pad = {"padx": 16, "pady": 5}
        body = ttk.Frame(self, padding=18)
        body.pack(fill="both", expand=True)
        ttk.Label(body, text="Schedule details", font=("Segoe UI", 16, "bold")).pack(anchor="w", pady=(0,12))
        self.vars = {
            "date": tk.StringVar(value=existing["event_date"] if existing else selected_date),
            "title": tk.StringVar(value=existing["title"] if existing else ""),
            "time": tk.StringVar(value=existing["event_time"] if existing else ""),
            "category": tk.StringVar(value=existing["category"] if existing else "Work"),
            "reminder": tk.StringVar(value=str(existing["reminder_minutes"] if existing else 0))
        }
        self._field(body, "Date (YYYY-MM-DD)", ttk.Entry(body, textvariable=self.vars["date"]))
        self._field(body, "Work / schedule title *", ttk.Entry(body, textvariable=self.vars["title"]))
        self._field(body, "Time (24-hour HH:MM, optional)", ttk.Entry(body, textvariable=self.vars["time"]))
        self._field(body, "Category", ttk.Combobox(body, textvariable=self.vars["category"], values=CATEGORIES, state="readonly"))
        self._field(body, "Reminder", ttk.Combobox(body, textvariable=self.vars["reminder"],
                    values=["0", "5", "10", "15", "30", "60", "1440"], state="readonly"))
        ttk.Label(body, text="Reminder choices: none, 5/10/15/30/60 minutes, or 1 day before", foreground="#64718a").pack(anchor="w", pady=(0,5))
        ttk.Label(body, text="Details / notes").pack(anchor="w", pady=(8,3))
        self.notes = tk.Text(body, height=5, wrap="word", font=("Segoe UI", 10), relief="solid", bd=1)
        self.notes.pack(fill="x")
        if existing:
            self.notes.insert("1.0", existing["notes"] or "")
        buttons = ttk.Frame(body)
        buttons.pack(fill="x", pady=(16,0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right", padx=(8,0))
        ttk.Button(buttons, text="Save schedule", style="Accent.TButton", command=self.save).pack(side="right")
        self.bind("<Return>", lambda e: self.save())
        self.wait_visibility()
        self.focus_force()

    def _field(self, parent, label, widget):
        ttk.Label(parent, text=label).pack(anchor="w", pady=(6,3))
        widget.pack(fill="x")

    def save(self):
        try:
            d = datetime.strptime(self.vars["date"].get().strip(), "%Y-%m-%d").date()
            title = self.vars["title"].get().strip()
            if not title:
                raise ValueError("Please enter a schedule title.")
            t = self.vars["time"].get().strip()
            if t:
                datetime.strptime(t, "%H:%M")
            reminder = int(self.vars["reminder"].get())
            notes = self.notes.get("1.0", "end").strip()
            self.result = {"event_date": d.isoformat(), "title": title, "event_time": t,
                           "category": self.vars["category"].get(), "notes": notes,
                           "reminder_minutes": reminder}
            self.destroy()
        except Exception as ex:
            messagebox.showerror("Check schedule details", str(ex), parent=self)

class YearPlanner(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Mr.Arun Udayasuriyan,Assistant Professor,Dept.of MCA,Faculty of IT & CS, Parul University")
        self.geometry("1440x950")
        self.minsize(1180, 820)
        self.configure(bg="#f3f6fb")
        self.selected_date = date(DEFAULT_YEAR, 1, 1)
        self.year = DEFAULT_YEAR
        self.always_on_top = tk.BooleanVar(value=True)
        self.search_var = tk.StringVar()
        self.month_frames = []
        self._style()
        self._build()
        self.render_all()
        self.after(15000, self.check_reminders)
        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _style(self):
        s = ttk.Style(self)
        try: s.theme_use("clam")
        except Exception: pass
        s.configure("TFrame", background="#f3f6fb")
        s.configure("Panel.TFrame", background="white")
        s.configure("TLabel", background="#f3f6fb", foreground="#17233b", font=("Segoe UI", 9))
        s.configure("Title.TLabel", font=("Segoe UI", 19, "bold"), foreground="#17233b")
        s.configure("Sub.TLabel", foreground="#68758d")
        s.configure("TButton", font=("Segoe UI", 9), padding=(9,6))
        s.configure("Accent.TButton", background="#3157d5", foreground="white", padding=(10,7))
        s.map("Accent.TButton", background=[("active","#2446b5")])
        s.configure("Treeview", rowheight=28, font=("Segoe UI", 9), background="white", fieldbackground="white")
        s.configure("Treeview.Heading", font=("Segoe UI", 9, "bold"))
        s.configure("TLabelframe", background="white")
        s.configure("TLabelframe.Label", background="white", font=("Segoe UI", 10, "bold"))

    def _build(self):
        header = tk.Frame(self, bg="#182544", padx=20, pady=13)
        header.pack(fill="x")
        tk.Label(header, text="YEAR PLANNER", bg="#182544", fg="white",
                 font=("Segoe UI", 17, "bold")).pack(side="left")
        tk.Label(header, text="Annual calendar · work · teaching · research · reminders",
                 bg="#182544", fg="#cbd5eb", font=("Segoe UI", 9)).pack(side="left", padx=18)
        ttk.Checkbutton(header, text="Always on top", variable=self.always_on_top,
                        command=self.set_topmost).pack(side="right", padx=8)
        ttk.Button(header, text="Export backup", command=self.export_backup).pack(side="right", padx=4)
        ttk.Button(header, text="Import backup", command=self.import_backup).pack(side="right", padx=4)

        toolbar = ttk.Frame(self, padding=(16,12,16,5))
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="Year:", font=("Segoe UI",10,"bold")).pack(side="left")
        self.year_var = tk.StringVar(value=str(self.year))
        yearbox = ttk.Spinbox(toolbar, from_=2020, to=2040, width=7, textvariable=self.year_var, command=self.change_year)
        yearbox.pack(side="left", padx=7)
        yearbox.bind("<Return>", lambda e: self.change_year())
        ttk.Button(toolbar, text="Today", command=self.go_today).pack(side="left", padx=5)
        ttk.Label(toolbar, text="Search schedules:", font=("Segoe UI",10,"bold")).pack(side="left", padx=(25,6))
        search = ttk.Entry(toolbar, textvariable=self.search_var, width=30)
        search.pack(side="left")
        search.bind("<KeyRelease>", lambda e: self.render_search())
        ttk.Button(toolbar, text="Clear", command=lambda: self.search_var.set("") or self.render_search()).pack(side="left", padx=5)

        self.content = ttk.Frame(self, padding=(16,5,16,14))
        self.content.pack(fill="both", expand=True)
        self.calendar_area = ttk.Frame(self.content)
        self.calendar_area.pack(side="left", fill="both", expand=True)
        right = ttk.Frame(self.content, style="Panel.TFrame", padding=12, width=370)
        right.pack(side="right", fill="y", padx=(14,0))
        right.pack_propagate(False)
        ttk.Label(right, text="Selected date", font=("Segoe UI",13,"bold"), background="white").pack(anchor="w")
        self.selected_label = ttk.Label(right, text="", background="white", style="Sub.TLabel")
        self.selected_label.pack(anchor="w", pady=(2,10))
        ttk.Button(right, text="+ Add schedule", style="Accent.TButton", command=self.add_event).pack(fill="x", pady=(0,10))
        cols = ("time","title","category")
        self.event_tree = ttk.Treeview(right, columns=cols, show="headings", height=10)
        for col, label, width in [("time","Time",55),("title","Schedule",190),("category","Type",85)]:
            self.event_tree.heading(col,text=label); self.event_tree.column(col,width=width,anchor="w")
        self.event_tree.pack(fill="x")
        self.event_tree.bind("<Double-1>", lambda e: self.edit_selected())
        row = ttk.Frame(right, style="Panel.TFrame")
        row.pack(fill="x", pady=7)
        ttk.Button(row, text="Edit", command=self.edit_selected).pack(side="left", expand=True, fill="x", padx=(0,4))
        ttk.Button(row, text="Delete", command=self.delete_selected).pack(side="left", expand=True, fill="x", padx=4)
        ttk.Separator(right).pack(fill="x", pady=10)
        ttk.Label(right, text="Annual search results", font=("Segoe UI",11,"bold"), background="white").pack(anchor="w")
        self.search_tree = ttk.Treeview(right, columns=("date","title"), show="headings", height=9)
        self.search_tree.heading("date",text="Date"); self.search_tree.heading("title",text="Matching schedule")
        self.search_tree.column("date",width=82); self.search_tree.column("title",width=245)
        self.search_tree.pack(fill="both",expand=True,pady=(5,0))
        self.search_tree.bind("<Double-1>", self.open_search_result)
        self.status = ttk.Label(self, text=f"Database: {DB_PATH}  |  Reminders are checked while the application is running",
                                style="Sub.TLabel", padding=(16,5))
        self.status.pack(fill="x", side="bottom")
        self.set_topmost()

    def set_topmost(self):
        self.attributes("-topmost", self.always_on_top.get())

    def change_year(self):
        try:
            y=int(self.year_var.get())
            if 1900 <= y <= 2100:
                self.year=y
                self.selected_date=date(y,1,1)
                self.render_all()
        except ValueError: pass

    def render_all(self):
        for child in self.calendar_area.winfo_children(): child.destroy()
        self.month_frames=[]
        # Four columns x three rows gives each month more vertical room.
        for row in range(3):
            self.calendar_area.rowconfigure(row, weight=1, uniform="monthrow")
        for col in range(4):
            self.calendar_area.columnconfigure(col, weight=1, uniform="monthcol")
        for m in range(1,13):
            r,c=divmod(m-1,4)
            frame=tk.Frame(self.calendar_area,bg="white",highlightbackground="#dfe5ef",highlightthickness=1,padx=8,pady=7)
            frame.grid(row=r,column=c,sticky="nsew",padx=5,pady=5)
            self.month_frames.append(frame)
            tk.Label(frame,text=calendar.month_name[m],bg="white",fg="#24365e",
                     font=("Segoe UI",10,"bold")).pack(anchor="w",pady=(0,4))
            grid=tk.Frame(frame,bg="white"); grid.pack(fill="both",expand=True)
            for i,dayname in enumerate(["S","M","T","W","T","F","S"]):
                tk.Label(grid,text=dayname,bg="white",fg="#8792a7",font=("Segoe UI",7,"bold"),
                         width=3).grid(row=0,column=i,padx=1,pady=1)
            weeks=calendar.monthcalendar(self.year,m)
            # Allocate six complete week rows for every month, including short months.
            weeks = weeks + [[0,0,0,0,0,0,0]] * (6 - len(weeks))
            for wr,week in enumerate(weeks,1):
                for wc,d in enumerate(week):
                    if d==0:
                        tk.Label(grid,text="",bg="white",width=3).grid(row=wr,column=wc,padx=1,pady=1)
                    else:
                        iso=f"{self.year}-{m:02d}-{d:02d}"
                        has=bool(self.events_on(iso))
                        chosen=self.selected_date.isoformat()==iso
                        today=date.today().isoformat()==iso
                        bg="#3157d5" if chosen else ("#fff0c9" if today else ("#eaf0ff" if has else "white"))
                        fg="white" if chosen else "#26344e"
                        text=f"{d}•" if has else str(d)
                        b=tk.Button(grid,text=text,width=3,bd=0,bg=bg,fg=fg,
                                    activebackground="#cbd8ff",font=("Segoe UI",7,"bold" if chosen or has else "normal"),
                                    command=lambda s=iso:self.select_date(s))
                        b.grid(row=wr,column=wc,padx=1,pady=1,ipady=2)
        self.refresh_selected()
        self.render_search()

    def events_on(self, iso):
        with connect() as con:
            return con.execute("SELECT id FROM events WHERE event_date=?", (iso,)).fetchall()

    def select_date(self, iso):
        self.selected_date=datetime.strptime(iso,"%Y-%m-%d").date()
        self.render_all()

    def refresh_selected(self):
        iso=self.selected_date.isoformat()
        self.selected_label.config(text=self.selected_date.strftime("%A, %d %B %Y"))
        for i in self.event_tree.get_children(): self.event_tree.delete(i)
        with connect() as con:
            rows=con.execute("SELECT * FROM events WHERE event_date=? ORDER BY event_time,title",(iso,)).fetchall()
        for e in rows:
            self.event_tree.insert("", "end", iid=str(e["id"]), values=(e["event_time"] or "—",e["title"],e["category"]))

    def add_event(self):
        dlg=EventDialog(self,self.selected_date.isoformat())
        if dlg.result:
            save_event(dlg.result); self.render_all()

    def edit_selected(self):
        sel=self.event_tree.selection()
        if not sel: return
        row=event_by_id(int(sel[0]))
        dlg=EventDialog(self,row["event_date"],row)
        if dlg.result:
            save_event(dlg.result,int(row["id"]))
            self.selected_date=datetime.strptime(dlg.result["event_date"],"%Y-%m-%d").date()
            self.year=self.selected_date.year; self.year_var.set(str(self.year)); self.render_all()

    def delete_selected(self):
        sel=self.event_tree.selection()
        if not sel: return
        if messagebox.askyesno("Delete schedule","Delete the selected schedule?"):
            delete_event(int(sel[0])); self.render_all()

    def render_search(self):
        if not hasattr(self,"search_tree"): return
        for i in self.search_tree.get_children(): self.search_tree.delete(i)
        q=self.search_var.get().strip()
        if not q: return
        rows=all_events(query=q)
        for e in rows[:150]:
            self.search_tree.insert("", "end", iid=f"s{e['id']}", values=(e["event_date"],e["title"]))

    def open_search_result(self,event=None):
        sel=self.search_tree.selection()
        if not sel:return
        event_id=int(sel[0][1:])
        row=event_by_id(event_id)
        if row:
            self.year=int(row["event_date"][:4]); self.year_var.set(str(self.year))
            self.selected_date=datetime.strptime(row["event_date"],"%Y-%m-%d").date()
            self.render_all()
            self.event_tree.selection_set(str(event_id)); self.event_tree.focus(str(event_id))

    def go_today(self):
        d=date.today()
        self.year=d.year; self.year_var.set(str(d.year)); self.selected_date=d; self.render_all()

    def check_reminders(self):
        now=datetime.now()
        with connect() as con:
            rows=con.execute("""SELECT * FROM events WHERE reminder_minutes>0 AND reminder_sent=0
                AND event_time IS NOT NULL AND event_time!=''""").fetchall()
            for e in rows:
                try:
                    start=datetime.strptime(e["event_date"]+" "+e["event_time"],"%Y-%m-%d %H:%M")
                    due=start-timedelta(minutes=int(e["reminder_minutes"]))
                    if due <= now <= start+timedelta(minutes=2):
                        con.execute("UPDATE events SET reminder_sent=1 WHERE id=?",(e["id"],))
                        self.after(0,lambda title=e["title"], dt=e["event_date"], tm=e["event_time"]:
                                   notify("Schedule reminder",f"{title}\n{dt} at {tm}"))
                except Exception: pass
        self.after(15000,self.check_reminders)

    def export_backup(self):
        path=filedialog.asksaveasfilename(defaultextension=".json",initialfile="year-planner-backup.json",
                filetypes=[("JSON backup","*.json")])
        if not path:return
        rows=all_events()
        data=[dict(r) for r in rows]
        with open(path,"w",encoding="utf-8") as f: json.dump(data,f,indent=2,ensure_ascii=False)
        messagebox.showinfo("Backup exported",f"Saved {len(data)} schedules.")

    def import_backup(self):
        path=filedialog.askopenfilename(filetypes=[("JSON backup","*.json")])
        if not path:return
        try:
            data=json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(data,list): raise ValueError("Backup must contain a list of schedules.")
            if not messagebox.askyesno("Import backup",f"Import {len(data)} schedules? Existing schedules with the same date, title and time will be replaced."):return
            with connect() as con:
                for e in data:
                    con.execute("""INSERT INTO events(event_date,title,event_time,category,notes,reminder_minutes,
                        reminder_sent,created_at,updated_at) VALUES(?,?,?,?,?,?,0,?,?)""",
                        (e["event_date"],e["title"],e.get("event_time",""),e.get("category","Work"),
                         e.get("notes",""),int(e.get("reminder_minutes",0)),datetime.now().isoformat(),datetime.now().isoformat()))
            self.render_all(); messagebox.showinfo("Import complete","Schedules imported.")
        except Exception as ex: messagebox.showerror("Import failed",str(ex))


    def on_close(self):
        self.destroy()

if __name__ == "__main__":
    init_db()
    app=YearPlanner()
    app.mainloop()
