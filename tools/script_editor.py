#!/usr/bin/env python3
"""
script_editor.py - edit the dialogue scripts as plain text, with live checks.

Run from the repository root (Python 3.8 or newer, nothing else to install;
on Linux the window needs Tk, e.g. "sudo apt install python3-tk"):

    python3 tools/script_editor.py                    open the editor window
    python3 tools/script_editor.py --redux            same, for the default Redux script
    python3 tools/script_editor.py export script.txt  write the whole script to a text file
    python3 tools/script_editor.py import script.txt  read it back into the .asm files

Plain-text rules (the same in the window and in exported files):
  * One line of text = one line in the text box. Line2, Line3 and Scroll are
    added for each new line automatically, in the usual order.
  * Other control codes are written in braces with their names from
    code/text/tbl/control_codes.txt: {WaitKey} waits for a button press,
    {Name} is the player's name, {Choose} makes a choice, and so on.
    A line that starts with {Line1}, {Line2}, {Line3} or {Scroll} uses that
    code instead of the automatic one.
  * The ellipsis character is !{Dots}; type it as {Dots}.
  * !End is added at the end of every message automatically.
  * The dictionary (!{the}, !{you} ...) is applied for you when saving,
    using as few bytes as possible.

Only messages whose text you changed are rewritten in the .asm files; every
other line of the files stays exactly as it was.
"""
import argparse
import os
import re
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text_check as tc  # noqa: E402

LINE_CODES = ("Line1", "Line2", "Line3", "Scroll")
NEXT = {None: "Line2", "Line1": "Line2", "Line2": "Line3", "Line3": "Scroll", "Scroll": "Scroll"}
DOTS = "…"
TOKEN = re.compile(r'"((?:[^"]|"")*)"|!(\w+)|\$([0-9A-Fa-f]{2})')
HEADER = re.compile(r"^=== (\d+) ===")


def asm_tokens(line):
    m = re.match(r"\s*db\s+(.*)", tc.strip_comment(line))
    return list(TOKEN.finditer(m.group(1))) if m else []


class Entry:
    """One message: where it sits in its file, its original text and its current text."""

    def __init__(self, number, path, label, first, last, note, text, size):
        self.number, self.path = number, path
        self.label, self.first, self.last = label, first, last   # line indexes in the file
        self.note = note
        self.original = self.text = text
        self.size = size              # bytes of the original message

    @property
    def changed(self):
        return self.text != self.original


class Script:
    def __init__(self, root=".", redux=False):
        self.root = root
        self.redux = redux
        self.tables = t = tc.Tables(root)
        self.paths = tc.SCRIPTS["redux" if redux else "retranslation"]
        self.dict_names = {}           # dictionary define name -> text it spells
        self.dict_by_text = []         # (text, name), longest first
        for line in tc.read(root, tc.DICTIONARY).splitlines():
            m = re.match(r"^!(\w+)\s*=.*?\$([0-9A-Fa-f]{2})", line)
            if m:
                self.dict_names[m.group(1)] = t.spell[int(m.group(2), 16)]
        self.dict_by_text = sorted(((v, k) for k, v in self.dict_names.items()),
                                   key=lambda x: -len(x[0]))
        self.inline = set()            # codes written inside quotes, like !{Name}
        for line in tc.read(root, tc.CONTROL).splitlines():
            m = re.match(r"^!(\w+)\s*=\s*(.*)", line.split(";")[0])
            if m and '"""' in m.group(2):
                self.inline.add(m.group(1))
        self.load()

    # ---------------------------------------------------------------- loading
    def load(self):
        self.files, self.entries, self.space = {}, [], {}
        for path in self.paths:
            with open(os.path.join(self.root, path), encoding="utf-8", newline="") as f:
                raw = f.read()
            newline = "\r\n" if "\r\n" in raw else "\n"
            lines = raw.split(newline)
            self.files[path] = SimpleNamespace(lines=lines, newline=newline)
            sizes = {}
            msgs, space = tc.assemble(self.tables, self.root, path, [], source=raw)
            for m in msgs:
                sizes[m.number] = len(m.data)
            self.space[path] = space
            i = 0
            while i < len(lines):
                m = re.match(r"\s*\.message_(\d+):(.*)", lines[i])
                if not m:
                    i += 1
                    continue
                note = m.group(2).strip().lstrip(";").strip()
                j = i + 1
                while j < len(lines) and not self.ends(lines[j]):
                    j += 1
                number = int(m.group(1))
                text = self.decode(lines[i + 1:j + 1])
                self.entries.append(Entry(number, path, i, i + 1, j, note, text,
                                          sizes.get(number, 0)))
                i = j + 1

    @staticmethod
    def ends(line):
        return any(t.group(2) == "End" for t in asm_tokens(line))

    def decode(self, block):
        """Turn the db lines of one message into plain text."""
        tokens = [t for line in block for t in asm_tokens(line)]
        out, prev, started = "", None, False
        for k, t in enumerate(tokens):
            if t.group(1) is not None:
                for m in re.finditer(r"!\{(\w+)\}|(.)", t.group(1).replace('""', '"')):
                    name = m.group(1)
                    if name is None:
                        out += m.group(2)
                    elif name in self.dict_names:
                        out += self.dict_names[name]
                    elif name == "Dots":
                        out += DOTS
                    else:
                        out += "{%s}" % name
                    started = True
            elif t.group(2):
                code = t.group(2)
                if code == "End" and k == len(tokens) - 1:
                    break
                if code in LINE_CODES:
                    if not started:
                        out += "{%s}" % code
                    elif code == NEXT[prev]:
                        out += "\n"
                    else:
                        out += "\n{%s}" % code
                    prev = code
                else:
                    out += "{%s}" % code
            else:
                out += "{$%s}" % t.group(3).upper()
                started = True
        return out

    # ---------------------------------------------------------------- encoding
    def parse(self, text):
        """Split plain text into (kind, value, text line) items.

        kinds: char, code, hex, newline.  Raises ValueError on unknown codes."""
        items, line = [], 1
        for m in re.finditer(r"\{(\$[0-9A-Fa-f]{2}|\w+)\}|(\n)|(.)", text):
            if m.group(2):
                line += 1
                items.append(("newline", None, line))
            elif m.group(3) == DOTS:
                items.append(("code", "Dots", line))
            elif m.group(3) is not None:
                if m.group(3) not in self.tables.char:
                    raise ValueError("line %d: %r is not in the font" % (line, m.group(3)))
                items.append(("char", m.group(3), line))
            elif m.group(1).startswith("$"):
                items.append(("hex", int(m.group(1)[1:], 16), line))
            elif m.group(1) in self.dict_names:
                items.extend(("char", c, line) for c in self.dict_names[m.group(1)])
            elif m.group(1) in self.tables.define:
                items.append(("code", m.group(1), line))
            else:
                raise ValueError("line %d: unknown code {%s}" % (line, m.group(1)))
        # newlines become line codes
        out, prev = [], None
        for k, (kind, value, ln) in enumerate(items):
            if kind == "newline":
                after = items[k + 1] if k + 1 < len(items) else None
                if after and after[0] == "code" and after[1] in LINE_CODES:
                    continue
                kind, value = "code", NEXT[prev]
            if kind == "code" and value in LINE_CODES:
                prev = value
            out.append((kind, value, ln))
        out.append(("code", "End", out[-1][2] if out else 1))
        return out

    def compress(self, s):
        """Shortest dictionary encoding of plain characters, as asm string text."""
        n = len(s)
        best = [0] * (n + 1)
        pick = [None] * (n + 1)
        for i in range(n - 1, -1, -1):
            best[i], pick[i] = best[i + 1] + 1, None
            for text, name in self.dict_by_text:
                if s.startswith(text, i):
                    cost = best[i + len(text)] + 1
                    if cost < best[i] or (cost == best[i] and pick[i] is None):
                        best[i], pick[i] = cost, (text, name)
        out, i = "", 0
        while i < n:
            if pick[i]:
                out += "!{%s}" % pick[i][1]
                i += len(pick[i][0])
            else:
                out += '""' if s[i] == '"' else s[i]
                i += 1
        return out

    def to_asm(self, text):
        """Plain text -> list of db lines (without the label)."""
        rows, row, chars, inline = [], [], "", ""

        def flush():
            nonlocal chars, inline
            if chars or inline:
                row.append('"%s"' % inline)
                chars = inline = ""

        for kind, value, ln in self.parse(text):
            if kind == "char":
                chars += value
                continue
            if chars:
                inline += self.compress(chars)
                chars = ""
            if kind == "code" and value in self.inline:
                inline += "!{%s}" % value
                continue
            flush()
            if kind == "hex":
                row.append("$%02X" % value)
            else:
                row.append("!" + value)
                if value in LINE_CODES:
                    rows.append(row)
                    row = []
        if chars:
            inline += self.compress(chars)
        flush()
        if row:
            rows.append(row)
        return ["\tdb " + ",".join(r) for r in rows]

    def to_bytes(self, text):
        """Plain text -> (byte, text line) list, as the game reads it."""
        data, chars, line = [], [], 1
        t = self.tables

        def flush():
            s = "".join(c for c, _ in chars)
            asm = self.compress(s)
            k = 0
            for m in re.finditer(r"!\{(\w+)\}|\"\"|(.)", asm):
                ln = chars[min(k, len(chars) - 1)][1] if chars else line
                if m.group(1):
                    data.extend((b, ln) for b in t.define[m.group(1)])
                    k += len(self.dict_names[m.group(1)])
                else:
                    data.append((t.char['"' if m.group(0) == '""' else m.group(2)], ln))
                    k += 1
            chars.clear()

        for kind, value, ln in self.parse(text):
            if kind == "char":
                chars.append((value, ln))
                continue
            if chars:
                flush()
            if kind == "hex":
                data.append((value, ln))
            else:
                data.extend((b, ln) for b in t.define[value])
        if chars:
            flush()
        return data

    # ---------------------------------------------------------------- checks
    def check(self, entry, strict=False):
        """Problems and box lines for one message's current text."""
        msg = tc.Message(entry.number, entry.path, 0)
        try:
            msg.data = self.to_bytes(entry.text)
        except ValueError as e:
            return [("ERROR", str(e))], [], 0
        problems = []
        args = SimpleNamespace(name_width=tc.NAME_WIDTH, skip=set(), strict=strict)
        tc.check(self.tables, [msg], args, problems)
        lines, _ = tc.layout(self.tables, msg, tc.NAME_WIDTH)
        out = [(kind, "line %d: %s" % (ln, text)) for kind, _, ln, _, text in problems]
        return out, lines, len(msg.data)

    def usage(self, path):
        used, room = self.space[path]
        for e in self.entries:
            if e.path == path and e.changed:
                try:
                    used += len(self.to_bytes(e.text)) - e.size
                except ValueError:
                    pass
        return used, room

    # ---------------------------------------------------------------- saving
    def save(self):
        """Write changed messages back into their .asm files. Returns count."""
        count = 0
        for path in self.paths:
            changed = [e for e in self.entries if e.path == path and e.changed]
            if not changed:
                continue
            f = self.files[path]
            for e in sorted(changed, key=lambda e: -e.first):
                f.lines[e.first:e.last + 1] = self.to_asm(e.text)
            with open(os.path.join(self.root, path), "w", encoding="utf-8", newline="") as out:
                out.write(f.newline.join(f.lines))
            count += len(changed)
        if count:
            keep = {(e.path, e.number): e.text for e in self.entries}
            self.load()
            for e in self.entries:
                e.text = e.original = keep.get((e.path, e.number), e.text)
        return count

    # ---------------------------------------------------------------- text files
    def export(self, path):
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write("# A Link to the Past Redux - %s script as plain text\n"
                    % ("Redux" if self.redux else "Retranslation"))
            f.write("# Edit the text under each === header and keep the headers.\n"
                    "# One line = one line in the text box. {WaitKey} = wait for a button.\n"
                    "# Read it back in with: python3 tools/script_editor.py import %s%s\n"
                    % (os.path.basename(path), " --redux" if self.redux else ""))
            for e in self.entries:
                f.write("\n=== %03d ===%s\n" % (e.number, "  " + e.note if e.note else ""))
                f.write(e.text + "\n")

    def import_text(self, path):
        """Read an exported file. Returns list of problems for unknown messages."""
        with open(path, encoding="utf-8") as f:
            content = f.read().replace("\r\n", "\n")
        found, current, buf = {}, None, []
        for line in content.split("\n"):
            m = HEADER.match(line)
            if m:
                if current is not None:
                    found[current] = buf
                current, buf = int(m.group(1)), []
            elif current is not None:
                buf.append(line)
        if current is not None:
            found[current] = buf
        notes = []
        by_number = {e.number: e for e in self.entries}
        for number, buf in found.items():
            e = by_number.get(number)
            if not e:
                notes.append("message %03d is not in the script, skipped" % number)
                continue
            while buf and buf[-1] == "":
                buf.pop()
            if buf and buf[0] == "" and not e.original.startswith("\n"):
                buf = buf[1:]
            # editors may strip trailing spaces: keep the original ones
            old = e.original.split("\n")
            for k, line in enumerate(buf):
                if k < len(old) and line.rstrip() == old[k].rstrip():
                    buf[k] = old[k]
            e.text = "\n".join(buf)
        return notes

    # ---------------------------------------------------------------- rewrap
    def width(self, text):
        try:
            data = self.to_bytes(text)
        except ValueError:
            return 0
        msg = tc.Message(0, "", 0)
        msg.data = data
        lines, _ = tc.layout(self.tables, msg, tc.NAME_WIDTH)
        return max((ln.width for ln in lines), default=0)

    def rewrap(self, text, number=None):
        """Refill the lines of each passage to the box width.

        Kept as they are: menus, lines with deliberate double spaces, the break after a line
        that ends a sentence or ends with a code such as {WaitKey}, lines that
        start with a line code, and the file/save menus."""
        if number in tc.SYSTEM:
            return text
        lines = text.split("\n")
        code_only = re.compile(r"^(\{[$\w]+\})*$")
        out, para = [], []

        def hard(line):
            return ("  " in line.rstrip() or ">" in line or not line.strip()
                    or code_only.match(line.strip()) is not None)

        def flush():
            if not para:
                return
            words = [w for w in " ".join(p.strip() for p in para).split(" ") if w]
            result, cur = [], ""
            for w in words:
                trial = (cur + " " + w) if cur else w
                if cur and self.width(trial) > tc.BOX_WIDTH:
                    result.append(cur)
                    cur = w
                else:
                    cur = trial
            result.append(cur)
            out.extend(result)
            para.clear()

        for line in lines:
            if hard(line):
                flush()
                out.append(line)
                continue
            if re.match(r"^\{(Line1|Line2|Line3|Scroll)\}", line):
                flush()
            para.append(line)
            end = line.rstrip()
            if end.endswith("}") or re.search("[.!?\u2026][\"')]?$", end):
                flush()
        flush()
        return "\n".join(out)


# ==================================================================== window
def run_window(script):
    import tkinter as tk
    from tkinter import messagebox, ttk

    if sys.platform.startswith("win"):
        try:                                    # sharp text on scaled Windows screens
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    root = tk.Tk()
    root.title("ALttP Redux script editor - %s" % ("Redux" if script.redux else "Retranslation"))
    root.geometry("%dx%d" % (root.winfo_screenwidth() * 0.85, root.winfo_screenheight() * 0.8))
    mono = ("Consolas", 12) if sys.platform.startswith("win") else ("DejaVu Sans Mono", 11)
    state = SimpleNamespace(entry=None, shown=[], loading=False)

    # ---- layout
    top = ttk.Frame(root, padding=4)
    top.pack(fill="x")
    ttk.Label(top, text="Find:").pack(side="left")
    find = tk.StringVar()
    ttk.Entry(top, textvariable=find, width=30).pack(side="left", padx=4)
    only_problems = tk.BooleanVar()
    only_changed = tk.BooleanVar()
    ttk.Checkbutton(top, text="Problems only", variable=only_problems).pack(side="left", padx=4)
    ttk.Checkbutton(top, text="Changed only", variable=only_changed).pack(side="left", padx=4)

    body = ttk.PanedWindow(root, orient="horizontal")
    body.pack(fill="both", expand=True)
    left = ttk.Frame(body)
    body.add(left, weight=0)
    listbox = tk.Listbox(left, font=mono, width=46, activestyle="none", exportselection=False)
    scroll = ttk.Scrollbar(left, command=listbox.yview)
    listbox.configure(yscrollcommand=scroll.set)
    scroll.pack(side="right", fill="y")
    listbox.pack(fill="both", expand=True)

    right = ttk.Frame(body, padding=(6, 0))
    body.add(right, weight=1)
    title = ttk.Label(right, font=("TkDefaultFont", 11, "bold"))
    title.pack(anchor="w")
    editor = tk.Text(right, font=mono, height=9, undo=True, wrap="none")
    editor.pack(fill="x", pady=(2, 6))
    ttk.Label(right, text="In the text box (168 px per line):").pack(anchor="w")
    preview = tk.Text(right, font=mono, height=9, wrap="none", background="#f4f4f4")
    preview.pack(fill="x")
    preview.tag_configure("over", foreground="#b00000")
    preview.tag_configure("pause", foreground="#606060")
    ttk.Label(right, text="Problems:").pack(anchor="w", pady=(6, 0))
    problems = tk.Text(right, font=mono, height=5, wrap="word")
    problems.pack(fill="both", expand=True)
    problems.tag_configure("ERROR", foreground="#b00000")

    bottom = ttk.Frame(root, padding=4)
    bottom.pack(fill="x")
    status = ttk.Label(bottom)
    status.pack(side="left")
    buttons = ttk.Frame(bottom)
    buttons.pack(side="right")

    def marker(entry):
        found, _, _ = script.check(entry)
        mark = "x" if any(k == "ERROR" for k, _ in found) else ("!" if found else " ")
        return mark, found

    def label(entry):
        mark, _ = marker(entry)
        first = entry.text.replace("\n", " ")
        first = first.replace("{Name}", "[Name]")
        first = re.sub(r"\{Number\d+\}", "#", first)
        first = re.sub(r"\{[$\w]+\}", "", first).strip()[:40]
        return "%03d %s%s %s" % (entry.number, "*" if entry.changed else " ", mark, first)

    def fill_list(*_):
        q = find.get().lower()
        listbox.delete(0, "end")
        state.shown = []
        for e in script.entries:
            if q and q not in e.text.lower() and q != "%03d" % e.number and q != str(e.number):
                continue
            if only_changed.get() and not e.changed:
                continue
            if only_problems.get() and marker(e)[0] == " ":
                continue
            state.shown.append(e)
            listbox.insert("end", label(e))
        if state.entry in state.shown:
            k = state.shown.index(state.entry)
            listbox.selection_set(k)
            listbox.see(k)

    def refresh_status():
        parts = []
        for path in script.paths:
            used, room = script.usage(path)
            parts.append("%s: %d of %d bytes, %d free" % (os.path.basename(path), used, room, room - used))
        n = sum(e.changed for e in script.entries)
        status.configure(text="   |   ".join(parts) + "   |   %d unsaved message(s)" % n)

    def show_check():
        e = state.entry
        found, lines, size = script.check(e)
        preview.configure(state="normal")
        preview.delete("1.0", "end")
        for ln in lines:
            text = ln.text.rstrip()
            bar = "#" * (ln.width // 6)
            row = "%-34s %3d px %s%s\n" % (text, ln.width, bar, "  [waits]" if ln.pause else "")
            tag = "over" if ln.width > tc.BOX_WIDTH else ""
            preview.insert("end", row, tag)
        preview.configure(state="disabled")
        problems.delete("1.0", "end")
        for kind, text in found:
            problems.insert("end", "%s  %s\n" % (kind, text), kind)
        if not found:
            problems.insert("end", "No problems.\n")
        title.configure(text="Message %03d%s   (%s, %d bytes)%s" % (
            e.number, "  - " + e.note if e.note else "", os.path.basename(e.path), size,
            "   * changed" if e.changed else ""))
        if e in state.shown:
            k = state.shown.index(e)
            listbox.delete(k)
            listbox.insert(k, label(e))
            listbox.selection_set(k)
        refresh_status()

    def select(_=None):
        sel = listbox.curselection()
        if not sel:
            return
        state.entry = state.shown[sel[0]]
        state.loading = True
        editor.delete("1.0", "end")
        editor.insert("1.0", state.entry.text)
        editor.edit_reset()
        editor.edit_modified(False)
        state.loading = False
        show_check()

    def edited(_=None):
        if state.loading or state.entry is None or not editor.edit_modified():
            return
        editor.edit_modified(False)
        state.entry.text = editor.get("1.0", "end-1c")
        show_check()

    def rewrap():
        if state.entry is None:
            return
        new = script.rewrap(state.entry.text, state.entry.number)
        editor.delete("1.0", "end")
        editor.insert("1.0", new)

    def revert():
        if state.entry is None:
            return
        editor.delete("1.0", "end")
        editor.insert("1.0", state.entry.original)

    def save(_=None):
        bad = [e.number for e in script.entries if e.changed
               and any(k == "ERROR" for k, _ in script.check(e)[0])]
        if bad and not messagebox.askyesno(
                "Save", "These messages still have errors: %s\nSave anyway?"
                % ", ".join("%03d" % n for n in bad)):
            return
        for path in script.paths:
            used, room = script.usage(path)
            if used > room:
                messagebox.showerror("Save", "%s would be %d bytes too big. Nothing was saved."
                                     % (path, used - room))
                return
        current = state.entry.number if state.entry else None
        n = script.save()
        state.entry = next((e for e in script.entries if e.number == current), None)
        fill_list()
        if state.entry:
            show_check()
        messagebox.showinfo("Save", "Saved %d changed message(s) into the .asm files." % n)

    def check_all():
        win = tk.Toplevel(root)
        win.title("All problems")
        win.geometry("900x500")
        box = tk.Listbox(win, font=mono)
        box.pack(fill="both", expand=True)
        rows = []
        for e in script.entries:
            for kind, text in script.check(e)[0]:
                rows.append(e)
                box.insert("end", "%03d  %-11s %s" % (e.number, kind, text))
        if not rows:
            box.insert("end", "No problems in the whole script.")

        def jump(_):
            sel = box.curselection()
            if sel and rows:
                find.set("")
                only_problems.set(False)
                only_changed.set(False)
                state.entry = rows[sel[0]]
                fill_list()
                select()
        box.bind("<Double-Button-1>", jump)

    for text, cmd in (("Rewrap lines", rewrap), ("Revert message", revert),
                      ("Check whole script", check_all), ("Save to .asm", save)):
        ttk.Button(buttons, text=text, command=cmd).pack(side="left", padx=3)

    listbox.bind("<<ListboxSelect>>", select)
    editor.bind("<<Modified>>", edited)
    find.trace_add("write", fill_list)
    only_problems.trace_add("write", fill_list)
    only_changed.trace_add("write", fill_list)
    root.bind("<Control-s>", save)
    root.bind("<Control-r>", lambda _: rewrap())

    def close():
        if any(e.changed for e in script.entries) and not messagebox.askyesno(
                "Quit", "You have unsaved changes. Quit without saving?"):
            return
        root.destroy()
    root.protocol("WM_DELETE_WINDOW", close)

    fill_list()
    if state.shown:
        listbox.selection_set(0)
        select()
    root.mainloop()


# ==================================================================== command line
def main():
    p = argparse.ArgumentParser(description="Edit the dialogue scripts as plain text.")
    p.add_argument("command", nargs="?", choices=["edit", "export", "import"], default="edit")
    p.add_argument("file", nargs="?", help="text file for export or import")
    p.add_argument("--redux", action="store_true", help="the default Redux script")
    p.add_argument("--root", default=".", help="repository folder (default: current folder)")
    p.add_argument("--rewrap", action="store_true", help="on import, rewrap changed messages")
    args = p.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    script = Script(args.root, args.redux)

    if args.command == "edit":
        run_window(script)
        return 0
    if not args.file:
        p.error("give the text file name")
    if args.command == "export":
        script.export(args.file)
        print("Wrote %d messages to %s" % (len(script.entries), args.file))
        return 0

    for note in script.import_text(args.file):
        print(note)
    changed = [e for e in script.entries if e.changed]
    if args.rewrap:
        for e in changed:
            e.text = script.rewrap(e.text, e.number)
    errors = 0
    for e in changed:
        for kind, text in script.check(e)[0]:
            print("%-11s msg %03d  %s" % (kind, e.number, text))
            errors += kind == "ERROR"
    for path in script.paths:
        used, room = script.usage(path)
        print("%s: %d of %d bytes, %d free" % (path, used, room, room - used))
        if used > room:
            print("Too big, nothing was saved.")
            return 1
    if errors:
        print("%d error(s) in changed messages. Nothing was saved; fix them and import again."
              % errors)
        return 1
    print("Saved %d changed message(s)." % script.save())
    return 0


if __name__ == "__main__":
    sys.exit(main())
