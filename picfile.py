"""Decode MicroProse .PIC images (Civilization 1).

A .PIC file is a list of sections: 'E0' (EGA colour map), 'M0' (256-colour
palette) and 'X0' (the image). The image is LZW-compressed like Unix
'compress' and the LZW output is run-length encoded (0x90 n = repeat the
previous byte).
"""
import struct

from PIL import Image


def _sections(data):
    i = 0
    while i + 4 <= len(data):
        tag, ln = data[i:i + 2], struct.unpack_from("<H", data, i + 2)[0]
        yield tag, data[i + 4:i + 4 + ln]
        i += 4 + ln


def _lzw(data, max_bits):
    """LZW as in Unix 'compress': codes start at 9 bits, read LSB-first;
    code 256 is reserved, so new entries start at 257; the width grows
    when the dictionary fills, and it resets after max_bits."""
    def fresh():
        return [bytes([i]) for i in range(256)] + [b""]

    out = bytearray()
    bitpos, nbits = 0, 9
    table, prev = fresh(), None
    total = len(data) * 8
    while bitpos + nbits <= total:
        byte, shift = bitpos >> 3, bitpos & 7
        code = (int.from_bytes(data[byte:byte + 4], "little") >> shift) & ((1 << nbits) - 1)
        bitpos += nbits
        if code == 256:
            table, nbits, prev = fresh(), 9, None
            continue
        if code < len(table):
            entry = table[code]
            if prev is not None:
                table.append(prev + entry[:1])
        elif prev is not None and code == len(table):
            entry = prev + prev[:1]
            table.append(entry)
        else:
            break                       # corrupt stream
        out += entry
        prev = entry
        if len(table) >= (1 << nbits):
            if nbits < max_bits:
                nbits += 1
            else:
                table, nbits, prev = fresh(), 9, None
    return bytes(out)


def _unrle(data):
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        if b == 0x90 and i + 1 < len(data):
            n = data[i + 1]
            if n == 0:
                out.append(0x90)
            else:
                out += out[-1:] * (n - 1)
            i += 2
        else:
            out.append(b)
            i += 1
    return bytes(out)


def load(path):
    """Return the image as an RGB PIL Image."""
    data = open(path, "rb").read()
    palette = None
    image = None
    for tag, body in _sections(data):
        if tag == b"M0":
            first, last = body[0], body[1]
            pal = [0] * 768
            for i in range(first, last + 1):
                r, g, b = body[2 + 3 * (i - first):5 + 3 * (i - first)]
                pal[3 * i:3 * i + 3] = [r * 4, g * 4, b * 4]   # 6-bit VGA
            palette = pal
        elif tag == b"X0":
            w, h = struct.unpack_from("<HH", body, 0)
            max_bits = body[4]
            pixels = _unrle(_lzw(body[5:], max_bits))[:w * h]
            pixels += bytes(w * h - len(pixels))
            image = Image.frombytes("P", (w, h), pixels)
    if image is None:
        raise ValueError("no image section")
    if palette:
        image.putpalette(palette)
    return image.convert("RGB")
