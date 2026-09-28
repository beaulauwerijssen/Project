import tkinter as tk
from tkinter import ttk
from time import monotonic


BG = "#101820"
PANEL = "#182630"
PANEL_ALT = "#213540"
TEXT = "#e8f1ec"
MUTED = "#91aaa9"
TEAL = "#48c2b1"
GOLD = "#e7bb65"
RED = "#e57970"


class SotOverlay(tk.Tk):
	def __init__(self):
		super().__init__()
		self.title("SOT Deckhand")
		self.geometry("390x700")
		self.minsize(350, 560)
		self.configure(bg=BG)
		self.attributes("-topmost", True)
		self.resizable(True, True)

		self.timer_running = False
		self.timer_started = 0.0
		self.elapsed_before_pause = 0.0
		self.loot = tk.IntVar(value=0)
		self.sinks = tk.IntVar(value=0)
		self.streak = tk.IntVar(value=0)
		self.timer_text = tk.StringVar(value="00:00:00")
		self.status_text = tk.StringVar(value="Ready to sail")
		self.notes_text = tk.StringVar()

		self._build_style()
		self._build_ui()
		self._tick()

	def _build_style(self):
		style = ttk.Style(self)
		style.theme_use("clam")
		style.configure("TCheckbutton", background=PANEL, foreground=TEXT, font=("Segoe UI", 10))
		style.map("TCheckbutton", background=[("active", PANEL)], foreground=[("active", TEAL)])
		style.configure("TNotebook", background=BG, borderwidth=0)
		style.configure("TNotebook.Tab", background=PANEL_ALT, foreground=MUTED, padding=(12, 7))
		style.map("TNotebook.Tab", background=[("selected", TEAL)], foreground=[("selected", BG)])

	def _label(self, parent, text, size=10, color=TEXT, weight="normal"):
		return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=color,
						font=("Segoe UI", size, weight))

	def _button(self, parent, text, command, accent=TEAL):
		return tk.Button(parent, text=text, command=command, bg=accent, fg=BG,
						 activebackground=TEXT, activeforeground=BG, relief="flat",
						 bd=0, padx=10, pady=6, font=("Segoe UI", 9, "bold"), cursor="hand2")

	def _build_ui(self):
		header = tk.Frame(self, bg=BG)
		header.pack(fill="x", padx=18, pady=(16, 8))
		self._label(header, "SOT DECKHAND", 17, TEAL, "bold").pack(side="left")
		self._label(header, "LIVE OVERLAY", 8, MUTED, "bold").pack(side="right", pady=5)

		status = tk.Frame(self, bg=PANEL, padx=14, pady=12)
		status.pack(fill="x", padx=14, pady=(0, 10))
		self._label(status, "SESSION TIMER", 8, MUTED, "bold").pack(anchor="w")
		tk.Label(status, textvariable=self.timer_text, bg=PANEL, fg=TEXT,
				 font=("Consolas", 28, "bold")).pack(anchor="w", pady=(2, 5))
		controls = tk.Frame(status, bg=PANEL)
		controls.pack(fill="x")
		self.timer_button = self._button(controls, "START VOYAGE", self.toggle_timer)
		self.timer_button.pack(side="left")
		self._button(controls, "RESET", self.reset_timer, PANEL_ALT).pack(side="left", padx=7)
		self._label(controls, "  " + "F8 pause / resume", 8, MUTED).pack(side="right", pady=7)

		stats = tk.Frame(self, bg=BG)
		stats.pack(fill="x", padx=14, pady=(0, 10))
		for title, variable, color in (("CHESTS SOLD", self.loot, GOLD), ("ENEMY SHIPS", self.sinks, RED), ("STREAK", self.streak, TEAL)):
			card = tk.Frame(stats, bg=PANEL, padx=10, pady=9)
			card.pack(side="left", expand=True, fill="x", padx=3)
			self._label(card, title, 8, MUTED, "bold").pack(anchor="w")
			value = tk.Label(card, textvariable=variable, bg=PANEL, fg=color, font=("Consolas", 20, "bold"))
			value.pack(anchor="w")
			row = tk.Frame(card, bg=PANEL)
			row.pack(anchor="w")
			self._button(row, "-", lambda v=variable: v.set(max(0, v.get() - 1)), PANEL_ALT).pack(side="left")
			self._button(row, "+", lambda v=variable: v.set(v.get() + 1), PANEL_ALT).pack(side="left", padx=3)

		notebook = ttk.Notebook(self)
		notebook.pack(fill="both", expand=True, padx=14, pady=(0, 14))
		self._build_checklist(notebook)
		self._build_notes(notebook)

		footer = tk.Frame(self, bg=BG)
		footer.pack(fill="x", padx=18, pady=(0, 12))
		tk.Label(footer, textvariable=self.status_text, bg=BG, fg=MUTED, font=("Segoe UI", 9)).pack(side="left")
		self._button(footer, "CLEAR SESSION", self.clear_session, RED).pack(side="right")
		self.bind("<F8>", lambda _event: self.toggle_timer())
		self.bind("<Escape>", lambda _event: self.withdraw())

	def _build_checklist(self, notebook):
		page = tk.Frame(notebook, bg=PANEL, padx=14, pady=12)
		notebook.add(page, text="CHECKLIST")
		self._label(page, "DECK CHECK", 11, GOLD, "bold").pack(anchor="w")
		self._label(page, "Mark tasks as you complete them.", 9, MUTED).pack(anchor="w", pady=(2, 10))
		tasks = ["Stock cannonballs", "Fill wood and food", "Check emissary flag", "Map route / next island", "Sell loot before logging off", "Lower flag and record grade"]
		self.check_vars = []
		for task in tasks:
			variable = tk.BooleanVar()
			self.check_vars.append(variable)
			ttk.Checkbutton(page, text=task, variable=variable).pack(anchor="w", pady=4)
		self._button(page, "RESET CHECKLIST", self.reset_checklist, PANEL_ALT).pack(anchor="w", pady=(12, 0))

	def _build_notes(self, notebook):
		page = tk.Frame(notebook, bg=PANEL, padx=14, pady=12)
		notebook.add(page, text="QUICK NOTES")
		self._label(page, "CAPTAIN'S LOG", 11, GOLD, "bold").pack(anchor="w")
		self._label(page, "Keep island names, map clues, or crew reminders here.", 9, MUTED).pack(anchor="w", pady=(2, 8))
		self.notes = tk.Text(page, height=12, wrap="word", bg=BG, fg=TEXT, insertbackground=TEAL,
							 relief="flat", padx=10, pady=8, font=("Segoe UI", 10))
		self.notes.pack(fill="both", expand=True)
		self._button(page, "SAVE NOTE", self.save_note, TEAL).pack(anchor="e", pady=(10, 0))

	def toggle_timer(self):
		if self.timer_running:
			self.elapsed_before_pause += monotonic() - self.timer_started
			self.timer_running = False
			self.timer_button.configure(text="RESUME VOYAGE")
			self.status_text.set("Voyage paused")
		else:
			self.timer_started = monotonic()
			self.timer_running = True
			self.timer_button.configure(text="PAUSE VOYAGE")
			self.status_text.set("Voyage in progress")

	def reset_timer(self):
		self.timer_running = False
		self.timer_started = 0.0
		self.elapsed_before_pause = 0.0
		self.timer_text.set("00:00:00")
		self.timer_button.configure(text="START VOYAGE")
		self.status_text.set("Ready to sail")

	def _tick(self):
		elapsed = self.elapsed_before_pause
		if self.timer_running:
			elapsed += monotonic() - self.timer_started
		hours, remainder = divmod(int(elapsed), 3600)
		minutes, seconds = divmod(remainder, 60)
		self.timer_text.set(f"{hours:02d}:{minutes:02d}:{seconds:02d}")
		self.after(500, self._tick)

	def reset_checklist(self):
		for variable in self.check_vars:
			variable.set(False)
		self.status_text.set("Checklist reset")

	def save_note(self):
		self.status_text.set("Note saved for this session")

	def clear_session(self):
		self.reset_timer()
		self.loot.set(0)
		self.sinks.set(0)
		self.streak.set(0)
		self.reset_checklist()
		self.notes.delete("1.0", "end")
		self.status_text.set("Session cleared")


if __name__ == "__main__":
	SotOverlay().mainloop()
