"""Small explicit inbox window. Nothing is read from the clipboard automatically."""
import argparse
from pathlib import Path
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    args = parser.parse_args()
    try:
        import tkinter as tk
        from tkinter import filedialog, ttk
    except ImportError:
        parser.error("Tk is unavailable. Use brain.py capture from your terminal.")
    base = Path(__file__).resolve().parent
    window = tk.Tk()
    window.title("Sezenu Brain  /  Inbox")
    frame = ttk.Frame(window, padding=22)
    frame.pack(fill="both", expand=True)
    frame.columnconfigure(0, weight=1)
    ttk.Label(frame, text=args.project, font=("Helvetica", 16, "bold")).grid(sticky="w")
    ttk.Label(frame, text="Link, document, video or captions (PDF requires pypdf)").grid(sticky="w", pady=(16, 4))
    source = ttk.Entry(frame, width=55)
    source.grid(row=2, column=0, sticky="ew")

    def choose():
        path = filedialog.askopenfilename(filetypes=[("Text", "*.txt *.md *.vtt *.srt *.csv *.pdf *.docx *.mp4 *.mov *.webm *.mkv *.m4v")])
        if path:
            source.delete(0, "end")
            source.insert(0, path)

    ttk.Button(frame, text="Browse", command=choose).grid(row=2, column=1, padx=6)
    ttk.Label(frame, text="Why keep this? (optional)").grid(sticky="w", pady=(14, 4))
    summary = ttk.Entry(frame)
    summary.grid(sticky="ew")
    status = ttk.Label(frame, text="Links are bookmarks. Add a summary for local videos.", wraplength=420)
    status.grid(sticky="w", pady=12)

    def save():
        src = source.get().strip()
        if not src or src.startswith("-"):
            status.config(text="Choose a file or paste a public URL.")
            return
        result = subprocess.run([sys.executable, "-I", "-B", str(base / "brain.py"),
                                 "capture", src, "--project=" + args.project,
                                 "--summary=" + summary.get()], cwd=base, capture_output=True,
                                encoding="utf8", errors="replace")
        status.config(text=(result.stdout or result.stderr).strip().splitlines()[-1])
        if result.returncode == 0:
            source.delete(0, "end")
            summary.delete(0, "end")

    ttk.Button(frame, text="Save to inbox", command=save).grid(sticky="w")
    source.focus_set()
    window.mainloop()


if __name__ == "__main__":
    main()
