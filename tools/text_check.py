#!/usr/bin/env python3
"""
text_check.py - checks that the dialogue scripts fit in the text boxes.

It reads the font table, dictionary, control codes and VWF width table from
the repository, turns every message into the bytes Asar will assemble, then
lays out each line the way the game's text box does and measures it in pixels.

Usage (run from the repository root, Python 3.8 or newer, no extra modules):

    python3 tools/text_check.py                 check the Retranslation script
    python3 tools/text_check.py --redux         check the default Redux script
    python3 tools/text_check.py --show 121 221  draw messages as they appear in the box
    python3 tools/text_check.py --all           also list every line with its width

Errors (exit code 1):
  * a line wider than the text box (168 px)
  * a character or !{...} code the tables don't know
  * a dialogue bank that no longer fits in its space

Warnings (exit code 0, review them by eye):
  * EARLY BREAK  the next line's first word would still fit on this line
                 (not after a finished sentence, unless --strict is given)
  * NO PAUSE     more than 3 lines shown without a !WaitKey in between
  * SPACING      double spaces inside a line
Messages with their own timing (!Window02, !WaitNN, !ScrollSpd) and the
file/save menus are not checked for early breaks or pauses.
Use --skip 183,261 to silence warnings for chosen messages.
"""
import argparse
import os
import re
import sys

BOX_WIDTH = 168          # usable pixels per line in the dialogue box
MAX_LINES = 3            # lines the box shows at once
NAME_WIDTH = 38          # player name: up to 6 letters, about 38 px when wide

SCRIPTS = {
    "retranslation": ["code/text/retranslation/dialogue_ret1.asm",
                      "code/text/retranslation/dialogue_ret2.asm"],
    "redux": ["code/text/dialogue1.asm", "code/text/dialogue2.asm"],
}
FONT = "code/text/tbl/main_font.txt"
DICTIONARY = "code/text/tbl/dictionary.txt"
CONTROL = "code/text/tbl/control_codes.txt"
VWF = "code/text/vwf.asm"

# Byte values of the text engine (see control_codes.txt)
SCROLL, LINE1, LINE2, LINE3 = 0x73, 0x74, 0x75, 0x76
WAITKEY, END, BANKEND = 0x7E, 0x7F, 0x80
NAME, NUMBER = 0x6A, 0x6C
CHOOSE = {0x68, 0x71, 0x72}
WITH_ARG = {0x6B, 0x6C, 0x6D, 0x6E, 0x77, 0x78, 0x79, 0x7A}
TIMED = {0x6B, 0x6E, 0x78}          # window, scroll speed, wait
SYSTEM = {1, 2, 3, 4, 6}             # file, save and number menus
DICT_FIRST = 0x88


def read(root, path):
    with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
        return f.read()


def hexbytes(s):
    return [int(x, 16) for x in re.findall(r"\$([0-9A-Fa-f]{2})", s)]


def lorom(address):
    """SNES LoROM address to file offset."""
    return (address >> 16 & 0x7F) * 0x8000 + (address & 0x7FFF)


class Tables:
    def __init__(self, root):
        # VWF widths: the active table, which ends at the "Original table" comment
        vwf = read(root, VWF).split("Original table")[0]
        self.width = []
        for line in vwf.splitlines():
            code = line.split(";")[0].strip()
            if code.startswith("db"):
                self.width += hexbytes(code)

        # Font: 'A' = $00
        self.char = {}
        for line in read(root, FONT).splitlines():
            m = re.match(r"^'(.)' = \$([0-9A-Fa-f]{2})", line)
            if m:
                self.char[m.group(1)] = int(m.group(2), 16)
        self.glyph = {v: k for k, v in self.char.items()}

        # Defines usable as !{name}: dictionary entries and inline control codes
        self.define = {}
        self.symbol = {}        # glyph byte -> name, e.g. $43 -> Dots
        for path in (CONTROL, DICTIONARY):
            for line in read(root, path).splitlines():
                m = re.match(r"^!(\w+)\s*=\s*(.*)", line.split(";")[0])
                if not m:
                    continue
                data = hexbytes(m.group(2))
                self.define[m.group(1)] = data
                if path == CONTROL and '"""' in m.group(2) and len(data) == 1:
                    self.symbol.setdefault(data[0], m.group(1))

        # What each dictionary byte spells, from its define name:
        # !and_ -> "and ", !4_ -> 4 spaces, !s_ -> "'s ", !nt_ -> "n't "
        self.spell = {}
        for line in read(root, DICTIONARY).splitlines():
            m = re.match(r"^!(\w+)\s*=.*?\$([0-9A-Fa-f]{2})", line)
            if not m:
                continue
            name, value = m.group(1), int(m.group(2), 16)
            if re.fullmatch(r"\d_", name):
                text = " " * int(name[0])
            elif name in ("s_", "nt_"):
                text = name[:-2] + "'" + name[-2] + " "
            else:
                text = name.replace("_", " ")
            self.spell[value] = text

    def w(self, byte):
        return self.width[byte] if byte < len(self.width) else 0

    def text_width(self, text, name_width):
        width = 0
        for chunk in re.split(r"(\[Name\])", text):
            if chunk == "[Name]":
                width += name_width
            else:
                width += sum(self.w(self.char[c]) for c in chunk if c in self.char)
        return width


class Message:
    def __init__(self, number, path, line):
        self.number, self.path, self.line = number, path, line
        self.data = []      # (byte, source line)


def strip_comment(raw):
    """Remove a ; comment that is outside quotes."""
    inside = False
    for i, c in enumerate(raw):
        if c == '"':
            inside = not inside
        elif c == ";" and not inside:
            return raw[:i]
    return raw


def text_bytes(tables, s, problems, path, lineno, number):
    out = []
    for m in re.finditer(r"!\{(\w+)\}|(.)", s):
        if m.group(1):
            data = tables.define.get(m.group(1))
            if data is None:
                problems.append(("ERROR", path, lineno, number,
                                 "unknown code !{%s}" % m.group(1)))
                continue
            out += data
        elif m.group(2) in tables.char:
            out.append(tables.char[m.group(2)])
        else:
            problems.append(("ERROR", path, lineno, number,
                             "character %r is not in the font" % m.group(2)))
    return out


def assemble(tables, root, path, problems, source=None):
    """Turn a dialogue .asm file into messages of bytes, like Asar would."""
    messages, current = [], None
    org = limit = None
    total = 0
    if source is None:
        source = read(root, path)
    for lineno, raw in enumerate(source.splitlines(), 1):
        code = strip_comment(raw)
        m = re.match(r"\s*org\s+\$([0-9A-Fa-f]+)", code)
        if m:
            org = int(m.group(1), 16)
        m = re.match(r"\s*(?:assert\s+pc\(\)\s*<=|warnpc)\s*\$([0-9A-Fa-f]+)", code)
        if m:
            limit = int(m.group(1), 16)
        m = re.match(r"\s*\.message_(\d+):", code)
        if m:
            current = Message(int(m.group(1)), path, lineno)
            messages.append(current)
            continue
        m = re.match(r"\s*db\s+(.*)", code)
        if not m or current is None:
            continue
        for tok in re.finditer(r'"((?:[^"]|"")*)"|!(\w+)|\$([0-9A-Fa-f]{2})', m.group(1)):
            if tok.group(1) is not None:
                data = text_bytes(tables, tok.group(1).replace('""', '"'), problems,
                                  path, lineno, current.number)
            elif tok.group(2):
                data = tables.define.get(tok.group(2))
                if data is None:
                    problems.append(("ERROR", path, lineno, current.number,
                                     "unknown code !%s" % tok.group(2)))
                    data = []
            else:
                data = [int(tok.group(3), 16)]
            current.data += [(b, lineno) for b in data]
            total += len(data)
    space = None
    if org is not None and limit is not None:
        space = (total, lorom(limit) - lorom(org))
    return messages, space


class Line:
    def __init__(self, start, src, space):
        self.start = start          # code that opened the line (Line1/2/3, Scroll)
        self.src = src              # source line number
        self.space = space          # width of a space
        self.text = ""              # readable text
        self.parts = []             # (text, width) for each piece
        self.pause = False          # !WaitKey after this line
        self.choose = False         # a choice cursor in this line

    @property
    def width(self):
        """Width without trailing spaces, which don't need room."""
        total = sum(w for t, w in self.parts)
        for t, w in reversed(self.parts):
            if t.strip():
                return total - (len(t) - len(t.rstrip())) * self.space
            total -= w
        return 0


def layout(tables, msg, name_width):
    """Split a message into box lines with pixel widths."""
    space = tables.w(tables.char[" "])
    lines, timed, cur = [], False, None
    data = msg.data
    i = 0
    while i < len(data):
        b, src = data[i]
        i += 1
        if cur is None:
            cur = Line(None, src, space)
            lines.append(cur)
        if b in (END, BANKEND):
            break
        if b in (SCROLL, LINE1, LINE2, LINE3):
            if b == LINE1 and not cur.text and cur.start is None:
                cur.start = b
            else:
                cur = Line(b, src, space)
                lines.append(cur)
        elif b == WAITKEY:
            cur.pause = True
        elif b == NAME:
            cur.text += "[Name]"
            cur.parts.append(("[Name]", name_width))
        elif b in WITH_ARG:
            i += 1                      # skip the argument byte
            if b in TIMED:
                timed = True
            if b == NUMBER:
                cur.text += "#"
                cur.parts.append(("#", tables.w(tables.char.get("0", 0x34))))
        elif b in CHOOSE:
            cur.choose = True
        elif b >= DICT_FIRST and b in tables.spell:
            t = tables.spell[b]
            cur.text += t
            cur.parts.append((t, sum(tables.w(tables.char[c]) for c in t)))
        elif b < len(tables.width):
            if b in tables.glyph:
                t = tables.glyph[b]
            elif tables.symbol.get(b) == "Dots":
                t = "…"
            else:
                t = "{%s}" % tables.symbol.get(b, "%02X" % b)
            cur.text += t
            cur.parts.append((t, tables.w(b)))
        # other codes (picture, item, select) take no room
    return [ln for ln in lines if ln.text or ln.start is not None], timed


def menu_like(line):
    return line.choose or ">" in line.text or line.text.startswith("  ") or not line.text.strip()


def check(tables, messages, args, problems):
    space = tables.w(tables.char[" "])
    for msg in messages:
        lines, timed = layout(tables, msg, args.name_width)
        for ln in lines:
            if ln.width > BOX_WIDTH:
                problems.append(("ERROR", msg.path, ln.src, msg.number,
                                 "line is %d px, %d too wide: %s"
                                 % (ln.width, ln.width - BOX_WIDTH, ln.text.rstrip())))
            if "  " in ln.text.strip() and not menu_like(ln) and msg.number not in args.skip:
                problems.append(("SPACING", msg.path, ln.src, msg.number,
                                 "double space: %s" % ln.text.rstrip()))
        if msg.number in args.skip or msg.number in SYSTEM or timed:
            continue
        for a, b in zip(lines, lines[1:]):
            if a.pause or menu_like(a) or menu_like(b) or b.start == LINE1:
                continue
            if not args.strict and re.search("[.!?…][\"')]?$", a.text.rstrip()):
                continue
            word = b.text.split(" ")[0]
            if not word or "#" in word:
                continue
            fit = a.width + space + tables.text_width(word, args.name_width)
            if fit <= BOX_WIDTH:
                problems.append(("EARLY BREAK", msg.path, a.src, msg.number,
                                 "%r would fit on this line (%d px): %s"
                                 % (word, fit, a.text.rstrip())))
        count = 0
        for ln in lines:
            count = 1 if ln.start == LINE1 else count + 1
            if count > MAX_LINES and not menu_like(ln):
                problems.append(("NO PAUSE", msg.path, ln.src, msg.number,
                                 "line %d since the last pause: %s" % (count, ln.text.rstrip())))
                count = 0
            if ln.pause:
                count = 0


def show(tables, messages, numbers, name_width):
    for msg in messages:
        if msg.number not in numbers:
            continue
        lines, _ = layout(tables, msg, name_width)
        print("Message %03d  (%s:%d)" % (msg.number, msg.path, msg.line))
        print("  +" + "-" * 44 + "+")
        for ln in lines:
            mark = " [pause]" if ln.pause else ""
            print("  |%-44s| %3d px%s" % (ln.text.rstrip()[:44], ln.width, mark))
        print("  +" + "-" * 44 + "+\n")


def main():
    p = argparse.ArgumentParser(description="Check that dialogue fits in the text boxes.")
    p.add_argument("--redux", action="store_true", help="check the default Redux script")
    p.add_argument("--root", default=".", help="repository folder (default: current folder)")
    p.add_argument("--name-width", type=int, default=NAME_WIDTH,
                   help="pixels counted for the player name (default %d)" % NAME_WIDTH)
    p.add_argument("--skip", default="", help="message numbers to skip warnings for, e.g. 183,261")
    p.add_argument("--strict", action="store_true",
                   help="also report early breaks after a finished sentence")
    p.add_argument("--show", nargs="+", type=int, metavar="N", help="draw these messages")
    p.add_argument("--all", action="store_true", help="list every line with its width")
    p.add_argument("--errors-only", action="store_true", help="hide warnings")
    args = p.parse_args()
    args.skip = {int(x) for x in args.skip.replace(" ", "").split(",") if x}
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    tables = Tables(args.root)
    problems, messages = [], []
    print("Text check: %s script, box %d px, name counted as %d px\n"
          % ("Redux" if args.redux else "Retranslation", BOX_WIDTH, args.name_width))
    for path in SCRIPTS["redux" if args.redux else "retranslation"]:
        msgs, space = assemble(tables, args.root, path, problems)
        messages += msgs
        if space:
            used, room = space
            print("  %-44s %3d messages, %5d of %5d bytes used, %4d free%s"
                  % (path, len(msgs), used, room, room - used,
                     "" if used <= room else "  TOO BIG"))
            if used > room:
                problems.append(("ERROR", path, 0, -1, "bank is %d bytes too big" % (used - room)))
    print()

    if args.show:
        show(tables, messages, set(args.show), args.name_width)
        return 0
    if args.all:
        for msg in messages:
            for ln in layout(tables, msg, args.name_width)[0]:
                print("%03d %3d  %s" % (msg.number, ln.width, ln.text.rstrip()))
        print()

    check(tables, messages, args, problems)
    order = ["ERROR", "EARLY BREAK", "NO PAUSE", "SPACING"]
    problems.sort(key=lambda x: (order.index(x[0]), x[3], x[2]))
    for kind, path, lineno, number, text in problems:
        if args.errors_only and kind != "ERROR":
            continue
        where = "%s:%d" % (path, lineno) if lineno else path
        num = "msg %03d" % number if number >= 0 else ""
        print("%-11s %-7s %s\n            %s" % (kind, num, where, text))
    errors = sum(1 for x in problems if x[0] == "ERROR")
    print("\n%d error(s), %d warning(s)" % (errors, len(problems) - errors))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
