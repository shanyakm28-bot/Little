"""
The chat window. Hidden until you press Ctrl+Alt+K, say "switch to typing", or type to Little.
Shows everything said in both voice and typing, so you can scroll back.
Closing it (X or Esc) just hides it, and Little keeps running.

All methods are safe to call from any thread: they queue work for the Tk thread.
"""
import queue
import tkinter as tk
from tkinter import font as tkfont

BG = "#16161d"
PANEL = "#1f1f29"
TEXT = "#e8e8ef"
MUTED = "#8a8aa0"
YOU = "#7cc4ff"
LITTLE = "#ffb86b"
ACCENT = "#6c63ff"


class ChatWindow:
    def __init__(self, on_send, on_mic, on_close):
        self.on_send, self.on_mic, self.on_close = on_send, on_mic, on_close
        self.q = queue.Queue()
        self.visible = False

        try:   # crisp text on high-DPI laptop screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass

        self.root = root = tk.Tk()
        root.withdraw()
        root.title("Little")
        root.configure(bg=BG)
        root.minsize(340, 420)
        w, h = 430, 600
        sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
        root.geometry(f"{w}x{h}+{sw - w - 30}+{sh - h - 80}")
        root.protocol("WM_DELETE_WINDOW", self._close_clicked)

        base = tkfont.nametofont("TkDefaultFont").actual()["family"]
        f_body = (base, 11)
        f_bold = (base, 11, "bold")
        f_title = (base, 14, "bold")

        # header
        top = tk.Frame(root, bg=PANEL, padx=14, pady=10)
        top.pack(fill="x")
        tk.Label(top, text="Little", font=f_title, fg=TEXT, bg=PANEL).pack(side="left")
        self.status_var = tk.StringVar(value="Asleep")
        tk.Label(top, textvariable=self.status_var, font=(base, 9), fg=MUTED, bg=PANEL).pack(side="right")

        # conversation
        mid = tk.Frame(root, bg=BG)
        mid.pack(fill="both", expand=True)
        self.log = tk.Text(mid, bg=BG, fg=TEXT, font=f_body, wrap="word", bd=0, padx=14, pady=10,
                           highlightthickness=0, state="disabled", cursor="arrow", spacing3=6)
        sb = tk.Scrollbar(mid, command=self.log.yview)
        self.log.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)
        self.log.tag_configure("you_name", foreground=YOU, font=f_bold)
        self.log.tag_configure("little_name", foreground=LITTLE, font=f_bold)
        self.log.tag_configure("system", foreground=MUTED, font=(base, 9, "italic"), justify="center")
        self.log.tag_configure("voice", foreground=MUTED, font=(base, 8))

        # input row
        bottom = tk.Frame(root, bg=PANEL, padx=10, pady=10)
        bottom.pack(fill="x")
        self.mic_btn = tk.Button(bottom, text="🎤", font=(base, 12), command=self.on_mic, bg=PANEL, fg=TEXT,
                                 activebackground=ACCENT, bd=0, padx=8, cursor="hand2")
        self.mic_btn.pack(side="left")
        self.entry = tk.Entry(bottom, font=f_body, bg=BG, fg=TEXT, insertbackground=TEXT, bd=0,
                              highlightthickness=1, highlightbackground="#33334a", highlightcolor=ACCENT)
        self.entry.pack(side="left", fill="x", expand=True, padx=8, ipady=7)
        tk.Button(bottom, text="Send", font=f_bold, command=self._send, bg=ACCENT, fg="white",
                  activebackground="#5a52e0", bd=0, padx=14, pady=4, cursor="hand2").pack(side="right")
        self.entry.bind("<Return>", lambda e: self._send())
        root.bind("<Escape>", lambda e: self._close_clicked())

        root.after(60, self._poll)

    # ----- called from any thread -----
    def add(self, who: str, text: str, via: str = ""):
        self.q.put(("add", who, text, via))

    def status(self, text: str):
        self.q.put(("status", text))

    def show(self):
        self.q.put(("show",))

    def hide(self):
        self.q.put(("hide",))

    def quit(self):
        self.q.put(("quit",))

    def run(self):
        self.root.mainloop()

    # ----- Tk thread only -----
    def _send(self):
        msg = self.entry.get().strip()
        if msg:
            self.entry.delete(0, "end")
            self.on_send(msg)

    def _close_clicked(self):
        self._hide()
        self.on_close()

    def _show(self):
        self.visible = True
        self.root.deiconify()
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(300, lambda: self.root.attributes("-topmost", False))
        self.root.focus_force()
        self.entry.focus_set()

    def _hide(self):
        self.visible = False
        self.root.withdraw()

    def _add(self, who, text, via):
        self.log.configure(state="normal")
        if who == "system":
            self.log.insert("end", text + "\n", "system")
        else:
            name = "You" if who == "you" else "Little"
            self.log.insert("end", name, "you_name" if who == "you" else "little_name")
            if via:
                self.log.insert("end", f"  {via}", "voice")
            self.log.insert("end", "\n" + text + "\n")
        self.log.configure(state="disabled")
        self.log.see("end")

    def _poll(self):
        try:
            while True:
                item = self.q.get_nowait()
                kind = item[0]
                if kind == "add":
                    self._add(*item[1:])
                elif kind == "status":
                    self.status_var.set(item[1])
                elif kind == "show":
                    self._show()
                elif kind == "hide":
                    self._hide()
                elif kind == "quit":
                    self.root.destroy()
                    return
        except queue.Empty:
            pass
        self.root.after(60, self._poll)
