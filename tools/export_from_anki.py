# -*- coding: utf-8 -*-
"""Export the eggrolls card templates and stylesheet from an Anki collection.

Anki stores note-type CSS and card templates as protobuf config blobs inside
`collection.anki2` (notetypes.config / templates.config). This script decodes
them with a tiny protobuf reader so it needs only the Python standard library.

Usage:
    python tools/export_from_anki.py --db "<path/to/collection.anki2>"
    python tools/export_from_anki.py --db "..." --out .
"""
import argparse
import os
import sqlite3
import sys

NT_ID = 1756866447451
# (template ord, output folder name under templates/)
TEMPLATES = [(0, "jp-zh"), (1, "zh-jp")]

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_varint(buf, i):
    result = shift = 0
    while True:
        byte = buf[i]
        i += 1
        result |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return result, i
        shift += 7


def decode_fields(buf):
    """Yield (field_number, wire_type, value) from a protobuf message."""
    i = 0
    while i < len(buf):
        key, i = read_varint(buf, i)
        field, wire = key >> 3, key & 7
        if wire == 0:
            value, i = read_varint(buf, i)
        elif wire == 1:
            value = buf[i:i + 8]
            i += 8
        elif wire == 2:
            length, i = read_varint(buf, i)
            value = buf[i:i + length]
            i += length
        elif wire == 5:
            value = buf[i:i + 4]
            i += 4
        else:
            raise ValueError("unsupported protobuf wire type %d" % wire)
        yield field, wire, value


def text_field(blob, field_number):
    for field, wire, value in decode_fields(blob):
        if field == field_number and wire == 2:
            return value.decode("utf-8")
    raise KeyError("protobuf field %d (string) not found" % field_number)


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    return len(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--db", required=True, help="path to collection.anki2 (Anki should be closed)")
    ap.add_argument("--ntid", type=int, default=NT_ID, help="note type id (default: eggrolls-JLPT10k-v3)")
    ap.add_argument("--out", default=ROOT, help="repository root to write into (default: repo root)")
    args = ap.parse_args()

    uri = "file:" + os.path.abspath(args.db).replace("\\", "/") + "?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.create_collation("unicase", lambda a, b: (a.lower() > b.lower()) - (a.lower() < b.lower()))

    row = con.execute("select config from notetypes where id=?", (args.ntid,)).fetchone()
    if not row:
        sys.exit("note type %d not found in %s" % (args.ntid, args.db))
    css = text_field(row[0], 3)
    wrote = [("styles/card.css", write_text(os.path.join(args.out, "styles", "card.css"), css))]

    for ord_, slug in TEMPLATES:
        row = con.execute(
            "select config from templates where ntid=? and ord=?", (args.ntid, ord_)
        ).fetchone()
        if not row:
            sys.exit("template ord=%d not found" % ord_)
        front = text_field(row[0], 1)
        back = text_field(row[0], 2)
        base = os.path.join(args.out, "templates", slug)
        wrote.append(("templates/%s/front.html" % slug, write_text(os.path.join(base, "front.html"), front)))
        wrote.append(("templates/%s/back.html" % slug, write_text(os.path.join(base, "back.html"), back)))

    con.close()
    for rel, size in wrote:
        print("wrote %-28s %6d chars" % (rel, size))


if __name__ == "__main__":
    main()
