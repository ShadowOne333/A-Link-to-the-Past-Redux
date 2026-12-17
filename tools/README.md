# Script tools

Two Python 3 scripts for editing the dialogue. Run them from the repository root. They need nothing beyond Python 3.8 or newer. On Linux, the editor window also needs Tk (for example `sudo apt install python3-tk`).

## script_editor.py: edit the script as plain text

```
python3 tools/script_editor.py              # editor window, Retranslation script
python3 tools/script_editor.py --redux      # editor window, default Redux script
```

The window lists every message. Select one to edit it as plain text. While you type, it shows each line as it will appear in the text box, with its width in pixels, and lists any problems. Other buttons:

- **Rewrap lines** refills the lines to the 168 px box width. It keeps pauses, menus and the line break after a finished sentence.
- **Check whole script** lists the problems in every message. Double-click one to open it.
- **Save to .asm** writes the changes into the dialogue files.

To use your own text editor instead, export the script and read it back in:

```
python3 tools/script_editor.py export script.txt
python3 tools/script_editor.py import script.txt            # add --rewrap to refill changed lines
```

The import checks every changed message first. If any message has an error, it saves nothing.

How the plain text works:

- **Line breaks:** one line of text is one line in the text box. `!Line2`, `!Line3` and `!Scroll` are added for you, in the usual order. A line that starts with `{Line1}`, `{Line2}`, `{Line3}` or `{Scroll}` uses that code instead.
- **Control codes:** other codes are written in braces, with their names from `code/text/tbl/control_codes.txt`, for example `{WaitKey}`, `{Name}`, `{Choose}` and `{Speed01}`.
- **Ellipsis:** `…` (typed as `{Dots}`) is `!{Dots}`.
- **End of message:** `!End` is added for you.
- **Dictionary:** codes such as `!{the}` are applied when saving, using as few bytes as possible.

Only the messages you change are rewritten. Every other line of the `.asm` files stays exactly as it was.

## text_check.py: check that everything fits

```
python3 tools/text_check.py                 # check the Retranslation script
python3 tools/text_check.py --redux         # check the default Redux script
python3 tools/text_check.py --show 121 221  # draw messages as they appear in the box
```

It reports these errors:

- a line wider than the 168 px box;
- a character or code that isn't in the tables;
- a dialogue bank that has outgrown its space.

It also gives warnings to check by eye:

- a line that breaks before it is full;
- more than 3 lines without a `{WaitKey}`;
- double spaces.

The tools read the font, width table and dictionary from `code/text`, so they stay correct if those files change.
