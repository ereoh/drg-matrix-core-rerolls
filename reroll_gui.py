"""Matrix Core Reroll: window for picking which unforged cores to reroll.

Run:  pythonw reroll_gui.py [--game-dir "<install folder>"] [--save "<path to ..._Player.sav>"]
"""
import argparse
import datetime
import os
import queue
import sys
import threading
import tkinter as tk
import traceback
from tkinter import messagebox, ttk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matrix_core_reroll as mcr  # noqa: E402

# ---------------------------------------------------------------- look

BG, PANEL, FIELD, LINE = '#16181c', '#1f2228', '#262a31', '#353a43'
TEXT, DIM, ACCENT, ACCENT_HI = '#e6e2d8', '#8d939c', '#e8952e', '#ffb04d'
CHECKED_BG, NEW_BG, WISH_BG = '#4a3516', '#1d3a26', '#3d3410'
GOLD = '#ffd54a'
DWARF_COLOR = {'Driller': '#f2c94c', 'Engineer': '#ff6b5e', 'Gunner': '#6fcf6f', 'Scout': '#5aa9ff'}
CATEGORY_TEXT = {'WeaponSkin': 'Paint Job', 'VictoryPose': 'Victory Pose'}
GRADE_TEXT = {'UnCommon': 'Uncommon'}
FONT = ('Segoe UI', 11)
BOLD = ('Segoe UI Semibold', 11)

COLUMNS = (  # id, heading, width, stretch
    ('check', '', 40, False),
    ('name', 'Core', 240, True),
    ('kind', 'Kind', 100, False),
    ('dwarf', 'Dwarf', 100, False),
    ('detail', 'Weapon / Slot', 250, True),
    ('grade', 'Grade', 100, False),
)


def detail(core):
    if core['kind'] == 'overclock':
        return core['weapon']
    return CATEGORY_TEXT.get(core['category'], core['category'])


def grade(core):
    v = core.get('type') or core.get('rarity') or ''
    return GRADE_TEXT.get(v, v)


def describe(core):
    return f"{core['name']} ({core['dwarf']} {detail(core)})"


def info(core):
    return ' · '.join(x for x in (core['dwarf'], mcr.KINDS[core['kind']][0], detail(core), grade(core)) if x)


def style_window(root):
    root.configure(bg=BG)
    s = ttk.Style(root)
    s.theme_use('clam')
    s.configure('.', background=BG, foreground=TEXT, fieldbackground=FIELD, bordercolor=LINE,
                lightcolor=PANEL, darkcolor=PANEL, troughcolor=PANEL, font=FONT)
    s.configure('TFrame', background=BG)
    s.configure('Panel.TFrame', background=PANEL)
    s.configure('TLabel', background=BG, foreground=TEXT)
    s.configure('Panel.TLabel', background=PANEL)
    s.configure('Dim.TLabel', foreground=DIM)
    s.configure('PanelDim.TLabel', background=PANEL, foreground=DIM)
    s.configure('Title.TLabel', foreground=ACCENT, font=('Segoe UI Semibold', 19))
    s.configure('Head.TLabel', background=PANEL, foreground=ACCENT, font=('Segoe UI Semibold', 13))
    s.configure('TButton', background=FIELD, foreground=TEXT, padding=(14, 6), borderwidth=1)
    s.map('TButton', background=[('disabled', PANEL), ('active', LINE)],
          foreground=[('disabled', DIM)])
    s.configure('Accent.TButton', background=ACCENT, foreground='#1a1206',
                font=('Segoe UI Semibold', 11), padding=(18, 7))
    s.map('Accent.TButton', background=[('disabled', LINE), ('active', ACCENT_HI)],
          foreground=[('disabled', DIM)])
    s.configure('TCombobox', fieldbackground=FIELD, background=FIELD, foreground=TEXT, arrowcolor=TEXT)
    s.map('TCombobox', fieldbackground=[('readonly', FIELD)], foreground=[('readonly', TEXT)])
    root.option_add('*TCombobox*Listbox.background', FIELD)
    root.option_add('*TCombobox*Listbox.foreground', TEXT)
    root.option_add('*TCombobox*Listbox.font', FONT)
    s.configure('Treeview', background=FIELD, fieldbackground=FIELD, foreground=TEXT, rowheight=31, font=FONT,
                borderwidth=0)
    s.map('Treeview', background=[], foreground=[])
    s.configure('Treeview.Heading', background=PANEL, foreground=DIM, relief='flat',
                font=('Segoe UI Semibold', 10))
    s.map('Treeview.Heading', background=[('active', LINE)])
    s.configure('Vertical.TScrollbar', background=PANEL, arrowcolor=DIM)
    s.configure('Wish.Treeview', background=PANEL, fieldbackground=PANEL, rowheight=29)
    s.map('Wish.Treeview', background=[('selected', LINE)])
    s.configure('TEntry', fieldbackground=FIELD, foreground=TEXT, insertcolor=TEXT, padding=5)


# ---------------------------------------------------------------- app

class App:
    def __init__(self, root, args):
        self.root, self.args = root, args
        self.catalog, self.state, self.save_path = {}, None, None
        self.checked = set()   # row ids (save offsets as str) ticked for reroll
        self.fresh = set()     # row ids rerolled this session
        self.matches = []      # cores listed under the wishlist search box
        self.settings = mcr.load_settings()
        self.jobs = queue.Queue()

        root.title('DRG Matrix Core Reroll')
        root.geometry(f'{min(1400, root.winfo_screenwidth() - 40)}x{min(920, root.winfo_screenheight() - 80)}')
        root.minsize(1160, 640)
        style_window(root)
        root.report_callback_exception = self.on_error
        self.build()
        self.load_async()

    # ------------------------------------------------------------ layout

    def build(self):
        outer = ttk.Frame(self.root, padding=16)
        outer.pack(fill='both', expand=True)

        top = ttk.Frame(outer)
        top.pack(fill='x')
        ttk.Label(top, text='MATRIX CORE REROLL', style='Title.TLabel').pack(side='left')
        self.save_label = ttk.Label(top, text='', style='Dim.TLabel')
        self.save_label.pack(side='right')

        body = ttk.Frame(outer)
        body.pack(fill='both', expand=True)
        self.build_wishlist(body)
        outer = ttk.Frame(body)  # the main column, left of the wishlist sidebar
        outer.pack(side='left', fill='both', expand=True)

        # class whitelist
        wl = ttk.Frame(outer, style='Panel.TFrame', padding=(14, 10))
        wl.pack(fill='x', pady=(12, 10))
        ttk.Label(wl, text='Class whitelist', style='Head.TLabel').grid(row=0, column=0, sticky='w')
        ttk.Label(wl, text='click a class to turn it on or off', style='PanelDim.TLabel') \
            .grid(row=0, column=1, columnspan=3, sticky='w', padx=(12, 0))
        self.class_vars, self.chips = {}, {}
        for i, d in enumerate(mcr.DWARVES):
            v = tk.BooleanVar(value=d in self.settings['classes'])
            v.trace_add('write', lambda *_: self.on_whitelist())
            self.class_vars[d] = v
            chip = tk.Label(wl, font=('Segoe UI Semibold', 12), width=13, pady=7, cursor='hand2',
                            highlightthickness=2, bd=0)
            chip.grid(row=1, column=i, sticky='w', padx=(0, 12), pady=(10, 0))
            chip.bind('<Button-1>', lambda e, v=v: v.set(not v.get()))
            self.chips[d] = chip
        self.class_summary = tk.Label(wl, bg=PANEL, fg=TEXT, font=BOLD, anchor='w')
        self.class_summary.grid(row=2, column=0, columnspan=4, sticky='w', pady=(10, 0))
        self.pool_label = ttk.Label(wl, text='', style='PanelDim.TLabel')
        self.pool_label.grid(row=3, column=0, columnspan=4, sticky='w', pady=(4, 0))
        self.paint_chips()

        # core list
        bar = ttk.Frame(outer)
        bar.pack(fill='x', pady=(4, 6))
        self.list_label = ttk.Label(bar, text='Your unforged cores', font=('Segoe UI Semibold', 13))
        self.list_label.pack(side='left')
        ttk.Label(bar, text='  click rows to choose which to reroll', style='Dim.TLabel').pack(side='left')
        self.show = tk.StringVar(value='All kinds')
        cb = ttk.Combobox(bar, textvariable=self.show, state='readonly', width=12, font=FONT,
                          values=('All kinds', 'Cosmetic', 'Overclock'))
        cb.pack(side='right')
        cb.bind('<<ComboboxSelected>>', lambda e: self.refresh_rows())
        ttk.Label(bar, text='Show ', style='Dim.TLabel').pack(side='right')

        tf = ttk.Frame(outer)
        tf.pack(fill='both', expand=True)
        self.tree = ttk.Treeview(tf, columns=[c[0] for c in COLUMNS], show='headings', selectmode='none')
        for cid, head, width, stretch in COLUMNS:
            self.tree.heading(cid, text=head, anchor='w')
            self.tree.column(cid, width=width, stretch=stretch, anchor='center' if cid == 'check' else 'w')
        for d, col in DWARF_COLOR.items():
            self.tree.tag_configure(d, foreground=col)
        self.tree.tag_configure('new', background=NEW_BG)
        self.tree.tag_configure('wish', background=WISH_BG, font=('Segoe UI Semibold', 11))
        self.tree.tag_configure('checked', background=CHECKED_BG)  # created last: wins over the others
        sb = ttk.Scrollbar(tf, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side='left', fill='both', expand=True)
        sb.pack(side='right', fill='y')
        self.tree.bind('<Button-1>', self.on_click)

        # actions
        act = ttk.Frame(outer)
        act.pack(fill='x', pady=(10, 0))
        ttk.Button(act, text='Select all', command=self.select_all).pack(side='left')
        ttk.Button(act, text='Clear', command=self.clear).pack(side='left', padx=(6, 0))
        ttk.Button(act, text='Reload save', command=self.load_async).pack(side='left', padx=(6, 0))
        self.reroll_btn = ttk.Button(act, text='Reroll selected', style='Accent.TButton',
                                     command=self.reroll, state='disabled')
        self.reroll_btn.pack(side='right')

        # log
        self.log = tk.Text(outer, height=11, bg=PANEL, fg=TEXT, insertbackground=TEXT, relief='flat',
                           font=('Segoe UI', 10), wrap='word', padx=10, pady=8, highlightthickness=0)
        self.log.pack(fill='x', pady=(12, 0))
        self.log.tag_configure('dim', foreground=DIM)
        self.log.tag_configure('ok', foreground='#6fcf6f')
        self.log.tag_configure('warn', foreground=ACCENT_HI)
        self.log.tag_configure('arrow', foreground=ACCENT)
        self.log.configure(tabs=('64', '360'))
        self.log.tag_configure('head', foreground=ACCENT, font=('Segoe UI Semibold', 11), spacing1=8, spacing3=4)
        self.log.tag_configure('was', foreground=DIM, font=('Segoe UI Semibold', 9))
        self.log.tag_configure('now', foreground='#6fcf6f', font=('Segoe UI Semibold', 9))
        self.log.tag_configure('old', overstrike=True)
        self.log.tag_configure('new', font=('Segoe UI Semibold', 11))
        self.log.tag_configure('gap', spacing3=8)
        self.log.tag_configure('wishbadge', foreground='#14110b', background=GOLD, font=('Segoe UI Semibold', 9))
        self.log.tag_configure('wishhead', foreground=GOLD, font=('Segoe UI Semibold', 11))
        for d, col in DWARF_COLOR.items():
            self.log.tag_configure(d, foreground=col)
        self.log.configure(state='disabled')

    def build_wishlist(self, parent):
        side = ttk.Frame(parent, style='Panel.TFrame', padding=(14, 10), width=370)
        side.pack(side='right', fill='y', padx=(14, 0))
        side.pack_propagate(False)
        self.wish_label = ttk.Label(side, text='★ Wishlist', style='Head.TLabel')
        self.wish_label.pack(anchor='w')
        ttk.Label(side, text='Cores you hope to roll. They are starred and\nhighlighted gold wherever they show up.',
                  style='PanelDim.TLabel', justify='left').pack(anchor='w', pady=(2, 8))

        ttk.Label(side, text='Add: search by name, dwarf or weapon', style='Panel.TLabel').pack(anchor='w')
        self.search = tk.StringVar()
        self.search.trace_add('write', lambda *_: self.refresh_search())
        entry = ttk.Entry(side, textvariable=self.search, font=FONT)
        entry.pack(fill='x', pady=(4, 4))
        entry.bind('<Return>', lambda e: self.add_wish())
        entry.bind('<Down>', lambda e: (self.results.focus_set(), self.results.selection_set(0)))
        self.results = tk.Listbox(side, height=7, bg=FIELD, fg=TEXT, font=('Segoe UI', 10), relief='flat',
                                  highlightthickness=0, activestyle='none', selectbackground=LINE,
                                  selectforeground=TEXT, exportselection=False)
        self.results.pack(fill='x')
        self.results.bind('<Double-Button-1>', lambda e: self.add_wish())
        self.results.bind('<Return>', lambda e: self.add_wish())
        ttk.Button(side, text='Add to wishlist', command=self.add_wish).pack(anchor='e', pady=(6, 12))

        self.wish_tree = ttk.Treeview(side, columns=('name', 'status'), show='headings',
                                      selectmode='browse', style='Wish.Treeview')
        self.wish_tree.heading('name', text='Core', anchor='w')
        self.wish_tree.heading('status', text='Status', anchor='w')
        self.wish_tree.column('name', width=232, stretch=True, anchor='w')
        self.wish_tree.column('status', width=100, stretch=False, anchor='w')
        for d, col in DWARF_COLOR.items():
            self.wish_tree.tag_configure(d, foreground=col)
        self.wish_tree.tag_configure('off', foreground=DIM)
        self.wish_tree.tag_configure('hit', background=WISH_BG, font=('Segoe UI Semibold', 11))
        self.wish_tree.pack(fill='both', expand=True)
        self.wish_tree.bind('<Delete>', lambda e: self.remove_wish())
        self.wish_tree.bind('<Double-Button-1>', lambda e: self.remove_wish())
        ttk.Button(side, text='Remove selected', command=self.remove_wish).pack(anchor='e', pady=(6, 0))

    # ------------------------------------------------------------ wishlist

    def wishes(self):
        return set(self.settings['wishlist'])

    def save_wishlist(self):
        try:
            mcr.save_settings(self.settings)
        except OSError:
            pass
        self.refresh_wishlist()
        self.refresh_search()
        if self.state:
            for iid in self.tree.get_children():
                self.paint(iid)

    def refresh_search(self):
        self.results.delete(0, 'end')
        self.matches = []
        words = self.search.get().lower().split()
        if not words or not self.catalog:
            return
        wished = self.wishes()
        for core in sorted(self.catalog.values(), key=lambda x: (x['name'], x['dwarf'])):
            hay = f"{core['name']} {info(core)}".lower()
            if core['guid'] not in wished and all(w in hay for w in words):
                self.matches.append(core)
                if len(self.matches) == 80:
                    break
        for i, core in enumerate(self.matches):
            self.results.insert('end', f"{core['name']}  ·  {core['dwarf']} {detail(core)}")
            self.results.itemconfig(i, foreground=DWARF_COLOR.get(core['dwarf'], TEXT))

    def add_wish(self):
        sel = self.results.curselection()
        if not sel and len(self.matches) == 1:
            sel = (0,)
        if not sel:
            return
        self.settings['wishlist'].append(self.matches[sel[0]]['guid'])
        self.save_wishlist()

    def remove_wish(self):
        sel = self.wish_tree.selection()
        if sel:
            self.settings['wishlist'].remove(sel[0])
            self.save_wishlist()

    def refresh_wishlist(self):
        self.wish_tree.delete(*self.wish_tree.get_children())
        cores = [self.catalog[g] for g in self.settings['wishlist'] if g in self.catalog]
        hits = 0
        if self.state:
            classes = self.classes()
            for core in sorted(cores, key=lambda x: (x['kind'], x['dwarf'], x['name'])):
                status = mcr.wish_status(core, self.state, classes)
                tags = [core['dwarf']]
                if status == 'waiting':
                    tags.append('hit')
                    hits += 1
                elif status != 'can':
                    tags.append('off')
                self.wish_tree.insert('', 'end', iid=core['guid'], tags=tags, values=(
                    ('★ ' if status == 'waiting' else '') + core['name'], mcr.WISH_STATUS[status]))
        self.wish_label.configure(text=f'★ Wishlist ({len(cores)})' + (f'  ·  {hits} at the Forge!' if hits else ''))

    def write_log(self, *parts):
        """parts: str or (str, tag)."""
        self.log.configure(state='normal')
        for p in parts:
            text, tag = (p, ()) if isinstance(p, str) else (p[0], p[1:])
            self.log.insert('end', text, tag)
        self.log.insert('end', '\n')
        self.log.see('end')
        self.log.configure(state='disabled')

    # ------------------------------------------------------------ loading

    def load_async(self):
        self.reroll_btn.configure(state='disabled')
        self.write_log(('Loading...', 'dim'))

        def work():
            try:
                game_dir = self.args.game_dir or mcr.find_game_dir()
                if not game_dir:
                    raise RuntimeError('Could not find Deep Rock Galactic. '
                                       'Start with --game-dir "<install folder>".')
                save = self.args.save or mcr.find_save(game_dir)
                if not save or not os.path.exists(save):
                    raise RuntimeError('Could not find your save file. '
                                       'Start with --save "<path to ..._Player.sav>".')
                catalog = self.catalog or mcr.load_catalog(
                    mcr.pak_path(game_dir), log=lambda m: self.jobs.put(('log', m)))
                self.jobs.put(('loaded', (catalog, save, mcr.SaveState(save, catalog))))
            except Exception as e:  # shown in the window
                self.jobs.put(('error', e))
        threading.Thread(target=work, daemon=True).start()
        self.poll()

    def poll(self):
        try:
            while True:
                what, val = self.jobs.get_nowait()
                if what == 'log':
                    self.write_log((val, 'dim'))
                elif what == 'error':
                    self.write_log((f'Error: {val}', 'warn'))
                    messagebox.showerror('Matrix Core Reroll', str(val))
                    return
                else:
                    self.catalog, self.save_path, self.state = val
                    self.save_label.configure(text=f'Save: {os.path.basename(self.save_path)}')
                    self.checked.clear()
                    self.refresh_rows()
                    self.write_log((f'Loaded {len(self.state.unforged)} unforged cores from '
                                    f'{self.save_path}', 'dim'))
                    waiting = [self.catalog[g] for _, g in self.state.unforged if g in self.wishes()]
                    if waiting:
                        self.write_log((f"★ Wishlist cores waiting at the Forge: "
                                        f"{', '.join(c['name'] for c in waiting)}", 'wishhead'))
                    return
        except queue.Empty:
            pass
        self.root.after(80, self.poll)

    # ------------------------------------------------------------ table

    def visible_kind(self):
        return {'Cosmetic': 'cosmetic', 'Overclock': 'overclock'}.get(self.show.get())

    def refresh_rows(self):
        self.tree.delete(*self.tree.get_children())
        if not self.state:
            return
        kind = self.visible_kind()
        rows = [(off, self.catalog[g]) for off, g in self.state.unforged]
        rows.sort(key=lambda r: (r[1]['kind'], r[1]['dwarf'], detail(r[1]), r[1]['name']))
        for off, core in rows:
            if kind and core['kind'] != kind:
                continue
            iid = str(off)
            self.tree.insert('', 'end', iid=iid, values=(
                '', core['name'], mcr.KINDS[core['kind']][0], core['dwarf'], detail(core), grade(core)))
            self.paint(iid)
        n = len(self.state.unforged)
        self.list_label.configure(text=f'Your unforged cores ({n})')
        self.update_counts()
        self.refresh_wishlist()

    def paint(self, iid):
        core = self.catalog[self.guid_at(iid)]
        tags = [core['dwarf']]
        if iid in self.fresh:
            tags.append('new')
        wished = core['guid'] in self.wishes()
        if wished:
            tags.append('wish')
        if iid in self.checked:
            tags.append('checked')
        self.tree.item(iid, tags=tags)
        self.tree.set(iid, 'check', '☑' if iid in self.checked else '☐')
        self.tree.set(iid, 'name', ('★ ' if wished else '') + core['name'])

    def guid_at(self, iid):
        return dict(self.state.unforged)[int(iid)]

    def on_click(self, event):
        if self.tree.identify_region(event.x, event.y) not in ('cell', 'tree'):
            return
        iid = self.tree.identify_row(event.y)
        if not iid:
            return
        self.checked ^= {iid}
        self.paint(iid)
        self.update_counts()

    def select_all(self):
        self.checked |= set(self.tree.get_children())
        for iid in self.tree.get_children():
            self.paint(iid)
        self.update_counts()

    def clear(self):
        self.checked.clear()
        for iid in self.tree.get_children():
            self.paint(iid)
        self.update_counts()

    # ------------------------------------------------------------ whitelist / pool

    def classes(self):
        return [d for d, v in self.class_vars.items() if v.get()]

    def paint_chips(self):
        for d, chip in self.chips.items():
            col = DWARF_COLOR[d]
            if self.class_vars[d].get():
                chip.configure(text=f'✓  {d}', bg=col, fg='#14110b', highlightbackground=col)
            else:
                chip.configure(text=f'✕  {d}', bg=PANEL, fg=DIM, highlightbackground=LINE)
        on = self.classes()
        if on:
            self.class_summary.configure(
                text=f"Whitelisted: {', '.join(on)}" + ('' if len(on) == len(mcr.DWARVES)
                                                        else f"   ·   excluded: {', '.join(d for d in mcr.DWARVES if d not in on)}"),
                fg=TEXT)
        else:
            self.class_summary.configure(text='No classes whitelisted: turn on at least one to reroll.', fg=ACCENT_HI)

    def on_whitelist(self):
        self.paint_chips()
        if hasattr(self, 'wish_tree'):
            self.refresh_wishlist()
        self.settings['classes'] = self.classes()
        try:
            mcr.save_settings(self.settings)
        except OSError:
            pass
        self.update_counts()

    def update_counts(self):
        if not self.state:
            return
        classes = self.classes()
        cos = len(mcr.eligible('cosmetic', self.catalog, self.state, classes))
        oc = len(mcr.eligible('overclock', self.catalog, self.state, classes))
        weapons = {x['weapon'] for x in self.catalog.values()
                   if x['kind'] == 'overclock' and x['dwarf'] in classes and self.state.owns_weapon(x)}
        self.pool_label.configure(
            text=f'Possible replacements: {cos} cosmetic · {oc} overclock  '
                 f'(overclocks only for the {len(weapons)} whitelisted weapons you own)'
            if classes else '')
        n = len(self.checked)
        self.reroll_btn.configure(text=f'Reroll selected ({n})' if n else 'Reroll selected',
                                  state='normal' if n and classes else 'disabled')

    # ------------------------------------------------------------ reroll

    def reroll(self):
        classes = self.classes()
        if not self.checked or not classes:
            return
        if mcr.game_is_running():
            messagebox.showwarning('Matrix Core Reroll',
                                   'Deep Rock Galactic is running.\nClose the game completely, then try again.')
            return
        state = mcr.SaveState(self.save_path, self.catalog)
        unforged = dict(state.unforged)
        picks = [(int(i), self.guid_at(i)) for i in sorted(self.checked, key=int)]
        if any(unforged.get(off) != g for off, g in picks):
            messagebox.showwarning('Matrix Core Reroll',
                                   'Your save changed since it was loaded. It has been reloaded; '
                                   'pick the cores again.')
            self.load_async()
            return

        n = len(picks)
        wished = [self.catalog[g]['name'] for _, g in picks if g in self.wishes()]
        if wished and not messagebox.askyesno(
                'Wishlist core selected',
                'These ticked cores are on your wishlist:\n\n' + '\n'.join('  ★ ' + w for w in wished)
                + '\n\nReroll them anyway?', icon='warning'):
            return
        if not messagebox.askyesno(
                'Reroll cores',
                f'Reroll {n} core{"s" if n > 1 else ""}?\n\n'
                'Each becomes a random core of the same kind (cosmetic or overclock) '
                f'for {", ".join(classes)} that you don\'t own yet'
                + (', and overclocks only for weapons you own' if any(
                    self.catalog[g]['kind'] == 'overclock' for _, g in picks) else '')
                + '.\n\nYour save is backed up first.'):
            return

        plan = mcr.plan_rerolls(picks, self.catalog, state, classes)
        swaps = [(off, old, new['guid']) for off, old, new in plan if new]
        for _, old, new in plan:
            if not new:
                self.write_log(('! ', 'warn'), f'No eligible replacement left for {describe(self.catalog[old])}; '
                               'kept it.')
        if not swaps:
            return
        if mcr.game_is_running():
            messagebox.showwarning('Matrix Core Reroll', 'Deep Rock Galactic started. Nothing was changed.')
            return
        backup = mcr.write_swaps(self.save_path, swaps)

        done = [(self.catalog[old], new) for _, old, new in plan if new]
        stamp = datetime.datetime.now().strftime('%H:%M:%S')
        wished = self.wishes()
        hits = [new for _, new in done if new['guid'] in wished]
        self.write_log((f'✔ Rerolled {len(done)} core{"s" if len(done) > 1 else ""}  ·  {stamp}', 'head'),
                       *([(f'   ★ {len(hits)} wishlist hit{"s" if len(hits) > 1 else ""}!', 'wishhead', 'head')]
                         if hits else []))
        for old, new in done:
            self.write_log(('  WAS', 'was'), ('\t',), (old['name'], 'old', old['dwarf']),
                           ('\t' + info(old), 'dim'))
            badge = [(' ★ WISHLIST ', 'wishbadge', 'gap'), ('  ', 'gap')] if new['guid'] in wished else []
            self.write_log(('  NOW', 'now', 'gap'), ('\t', 'gap'), *badge,
                           (new['name'], 'new', new['dwarf'], 'gap'), ('\t' + info(new), 'dim', 'gap'))
        self.write_log((f'Backup: {backup}', 'dim'))
        self.fresh |= {str(off) for off, _, _ in swaps}
        self.checked.clear()
        self.state = mcr.SaveState(self.save_path, self.catalog)
        self.refresh_rows()

    def on_error(self, exc, val, tb):
        traceback.print_exception(exc, val, tb)
        self.write_log((f'Error: {val}', 'warn'))
        messagebox.showerror('Matrix Core Reroll',
                             f'{val}\n\nNothing was changed unless a ✔ line was shown in the log.')


def main():
    ap = argparse.ArgumentParser(description=mcr.__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--game-dir', help='Deep Rock Galactic install folder (auto-detected for Steam)')
    ap.add_argument('--save', help='path to your *_Player.sav (auto-detected)')
    args = ap.parse_args()
    try:  # crisp text on high-DPI screens
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass
    root = tk.Tk()
    App(root, args)
    root.mainloop()


if __name__ == '__main__':
    main()
