"""Opens Riot's champion artwork.

The artwork comes as JPG files, which Python cannot open by itself. This small reader does it in half of the size, which is
all the window needs. It understands the usual kind of JPG (baseline, Huffman). Others are refused with a ValueError.
"""

from itertools import chain
from math import cos, pi, sqrt

ORDER = (0, 1, 8, 16, 9, 2, 3, 10, 17, 24, 32, 25, 18, 11, 4, 5, 12, 19, 26, 33, 40, 48, 41, 34, 27, 20, 13, 6, 7, 14, 21, 28, 35,
         42, 49, 56, 57, 50, 43, 36, 29, 22, 15, 23, 30, 37, 44, 51, 58, 59, 52, 45, 38, 31, 39, 46, 53, 60, 61, 54, 47, 55, 62, 63)
# Only the 4 x 4 coarsest parts of each 8 x 8 block are needed for half of the size.
SMALL = {place: (place >> 3) * 4 + (place & 7) for place in range(64) if place >> 3 < 4 and place & 7 < 4}
C1, C2, C3 = cos(pi / 8) / sqrt(2), .5, cos(3 * pi / 8) / sqrt(2)


def open_half(data, share=1.0):
    """Return (width, height, [red, green, blue]) in half of the size. share: how much of the height is needed, from the top."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("not a JPG file")
    place, scales, tables, parts, restart = 2, {}, {}, [], 0
    while True:
        if data[place] != 255:
            raise ValueError("broken JPG file")
        kind = data[place + 1]
        if kind == 255:
            place += 1
            continue
        size = data[place + 2] << 8 | data[place + 3]
        body = data[place + 4:place + 2 + size]
        if kind == 0xDB:
            while body:
                if body[0] >> 4:
                    raise ValueError("this kind of JPG is not supported")
                scales[body[0] & 15], body = body[1:65], body[65:]
        elif kind == 0xC4:
            while body:
                counts, name = body[1:17], body[0]
                values = body[17:17 + sum(counts)]
                tables[name], body = lookup(counts, values), body[17 + len(values):]
        elif kind == 0xC0:
            depth, height, width = body[0], body[1] << 8 | body[2], body[3] << 8 | body[4]
            parts = [[body[i], body[i + 1] >> 4, body[i + 1] & 15, body[i + 2]] for i in range(6, len(body), 3)]
            if depth != 8 or len(parts) != 3 or any(p[1:3] != [1, 1] for p in parts[1:]) or parts[0][1:3] not in (
                    [1, 1], [2, 1], [2, 2]):
                raise ValueError("this kind of JPG is not supported")
        elif 0xC1 <= kind <= 0xCF:
            raise ValueError("this kind of JPG is not supported")
        elif kind == 0xDD:
            restart = body[0] << 8 | body[1]
        elif kind == 0xDA:
            used = {body[i]: (tables[body[i + 1] >> 4], tables[16 | body[i + 1] & 15]) for i in range(1, 1 + 2 * body[0], 2)}
            place += 2 + size
            break
        place += 2 + size
    across, down = parts[0][1], parts[0][2]
    columns, rows = -(-width // (8 * across)), -(-height // (8 * down))
    rows = max(1, min(rows, -int(-rows * share // 1)))
    planes = blocks(data, place, [(*used[p[0]], scales[p[3]], p[1] * p[2]) for p in parts], columns * rows, columns, restart,
                    across, down)
    new_width, new_height = width // 2, min(height // 2, rows * 4 * down)
    return new_width, new_height, colors(planes, new_width, new_height, columns * 4 * across, across, down)


def lookup(counts, values):
    """A table with an answer for every 16 bits: (length of the code, value)."""
    table, code, number = [(0, 0)] * 65536, 0, 0
    for length, count in enumerate(counts, 1):
        for _ in range(count):
            start = code << (16 - length)
            table[start:start + (1 << (16 - length))] = [(length, values[number])] * (1 << (16 - length))
            code, number = code + 1, number + 1
        code <<= 1
    return table


def blocks(data, place, parts, count, columns, restart, across, down):
    """Read all blocks. Returns one list of pixel rows per part (brightness, blue, red), four rows for every row of blocks."""
    pieces = data[place:].split(b"\xff")
    # An FF inside the picture is written as FF 00. FF D0 to FF D7 start a new piece.
    clean, pieces_done = [bytearray(pieces[0])], pieces[1:]
    for piece in pieces_done:
        if piece[:1] == b"\0":
            clean[-1] += b"\xff" + piece[1:]
        elif piece and 0xD0 <= piece[0] <= 0xD7:
            clean.append(bytearray(piece[1:]))
        else:
            break
    planes = [[], [], []]
    done = 0
    lines = [[[] for _ in range(4 * (down if n == 0 else 1))] for n in range(3)]
    for piece in clean:
        piece += b"\0\0\0\0\0\0\0\0"
        bits, held, at, end, last = 0, 0, 0, len(piece), [0, 0, 0]
        for _ in range(restart or count):
            if done == count:
                break
            for n, (first, other, scale, blocks_each) in enumerate(parts):
                for b in range(blocks_each):
                    # The average brightness of the block.
                    while held < 32 and at < end:
                        bits, held, at = bits << 8 | piece[at], held + 8, at + 1
                    if held < 32:
                        raise ValueError("the JPG file ends too early")
                    length, size = first[bits >> held - 16 & 65535]
                    held -= length
                    if size:
                        held -= size
                        value = bits >> held & (1 << size) - 1
                        last[n] += value if value >> size - 1 else value - (1 << size) + 1
                    bits &= (1 << held) - 1
                    block = [last[n] * scale[0], 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
                    # The details.
                    k, flat = 1, True
                    while k < 64:
                        while held < 32 and at < end:
                            bits, held, at = bits << 8 | piece[at], held + 8, at + 1
                        length, value = other[bits >> held - 16 & 65535]
                        held -= length
                        size = value & 15
                        if not size:
                            if value != 240:
                                break
                            k += 16
                            continue
                        k += value >> 4
                        held -= size
                        if k > 24:  # Too fine for half of the size. Only skip it.
                            k += 1
                            continue
                        small = SMALL.get(ORDER[k])
                        if small is not None:
                            value = bits >> held & (1 << size) - 1
                            block[small] = (value if value >> size - 1 else value - (1 << size) + 1) * scale[k]
                            flat = False
                        k += 1
                    bits &= (1 << held) - 1
                    rows = lines[n]
                    top = 4 * (b // across) if n == 0 else 0
                    if flat:
                        level = [block[0] / 8] * 4
                        for y in range(top, top + 4):
                            rows[y] += level
                    else:
                        turn(block, rows, top)
            done += 1
            if not done % columns:
                for plane, some in zip(planes, lines):
                    plane.extend(some)
                lines = [[[] for _ in some] for some in lines]
    return planes


def turn(block, rows, top):
    """From frequencies to 4 x 4 pixels, added to the end of four rows."""
    middle = []
    for i in range(4):
        a, b, c, d = block[i], block[i + 4], block[i + 8], block[i + 12]
        e, f, g, h = (a + c) * C2, (a - c) * C2, b * C1 + d * C3, b * C3 - d * C1
        middle.append((e + g, f + h, f - h, e - g))
    first, second, third, fourth = middle
    for y in range(4):
        a, b, c, d = first[y], second[y], third[y], fourth[y]
        e, f, g, h = (a + c) * C2, (a - c) * C2, b * C1 + d * C3, b * C3 - d * C1
        rows[top + y] += (((e + g) / 2, (f + h) / 2, (f - h) / 2, (e - g) / 2))


def colors(planes, width, height, stride, across, down):
    """From brightness and color to red, green and blue."""
    bright, blue, red = planes
    limit = bytes(max(0, min(255, i - 512)) for i in range(1280))  # 0 to 255, also for numbers a bit outside.
    out = [], [], []
    for y in range(height):
        line = bright[y]
        b, r = blue[y // down], red[y // down]
        if across == 2:
            b, r = (list(chain.from_iterable(zip(x, x))) for x in (b, r))
        line = [v + 640.5 for v in line[:width]]
        out[0].append(bytes([limit[int(v + 1.402 * c)] for v, c in zip(line, r)]))
        out[1].append(bytes([limit[int(v - .344136 * c - .714136 * d)] for v, c, d in zip(line, b, r)]))
        out[2].append(bytes([limit[int(v + 1.772 * c)] for v, c in zip(line, b)]))
    return [b"".join(rows) for rows in out]
