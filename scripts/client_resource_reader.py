"""Bounds-checked reader for the Steam client's local IES tables.

Format reference: https://github.com/Lectem/IESparser/blob/master/IES.h
Only table data is decoded. No third-party executable is downloaded or run.
"""
import hashlib
import json
import math
import struct
from pathlib import Path

# Read-only reader adapted from ge-ai-dev/current/shared-tools/read_ies.py.
# IES format reference above; IPF name decoding follows prepare_ui_test.names.
import zipfile

PASSWORD = bytes.fromhex('256620256620257320257320ffffffff3f5b20ffffffff3f25662025662025732068202573202e3f2e20202058ff2424')


def archive_entries(path):
    """ZipFile owns encryption flags, decompression, declared sizes and CRC checks."""
    with path.open('rb') as handle, zipfile.ZipFile(path) as archive:
        for info in archive.infolist():
            handle.seek(info.header_offset + 26)
            length = struct.unpack('<H', handle.read(2))[0]
            handle.seek(info.header_offset + 30)
            name = zipfile._ZipDecrypter(PASSWORD)(handle.read(length)).decode('utf-8')
            yield name.replace('\\', '/'), archive.read(info, pwd=PASSWORD)



def xor_text(raw,errors='strict'):
    raw = raw.split(b'\0', 1)[0]
    return bytes(b ^ 1 for b in raw).decode('utf8',errors)


def read_table(raw,text_errors='strict'):
    if len(raw) < 92:
        raise ValueError('Truncated IES header')
    version, columns_size, rows_size, total = struct.unpack_from('<4I', raw, 64)
    marker, count, columns, numbers, strings = struct.unpack_from('<5H', raw, 80)
    row_offset = total - rows_size
    column_offset = row_offset - columns_size
    if total != len(raw) or numbers + strings != columns or columns_size != columns * 134:
        raise ValueError('Invalid IES size/counts')
    if count == 0 and columns == 0 and total == 92:
        return {'name': raw[:64].split(b'\0')[0].decode('ascii'), 'version': version,
                'sha256': hashlib.sha256(raw).hexdigest(), 'number_width': 0, 'schema': [], 'rows': []}
    if marker != 1 or column_offset != (220 if version == 3 else 92) or row_offset > total:
        raise ValueError('Unsupported IES layout')
    schema = []
    for p in range(column_offset, row_offset, 134):
        name = xor_text(raw[p:p+64])
        # Current SEA files store a DWORD type followed by a WORD value index.
        # Do not copy the older parser's C++ structure packing assumption.
        kind, index = struct.unpack_from('<IH', raw, p+128)
        if kind not in (0, 1, 2) or index >= (numbers if kind == 0 else strings):
            raise ValueError('Invalid IES column index/type')
        schema.append((name, kind, index))
    if len({n for n, _, _ in schema}) != columns:
        raise ValueError('Duplicate IES columns')

    def rows_at_width(width):
        pos, rows = row_offset, []
        def take(size):
            nonlocal pos
            if size < 0 or pos + size > total:
                raise ValueError('Truncated IES row')
            value = raw[pos:pos+size]
            pos += size
            return value
        def text():
            size = struct.unpack('<H', take(2))[0]
            return xor_text(take(size),errors=text_errors)
        for _ in range(count):
            row_id = struct.unpack('<I', take(4))[0]
            row_name = text()
            numeric = struct.unpack('<' + ('f' if width == 4 else 'd') * numbers, take(width*numbers))
            if not all(math.isfinite(v) for v in numeric):
                raise ValueError('Nonfinite IES value')
            textual = [text() for _ in range(strings)]
            take(strings)
            row = {n: numeric[i] if k == 0 else textual[i] for n, k, i in schema}
            row['_row_id'], row['_row_name'] = row_id, row_name
            if 'ClassID' in row and row['ClassID'] != row_id:
                raise ValueError('IES row ID/column mismatch')
            rows.append(row)
        if pos != total:
            raise ValueError('IES trailing bytes')
        return rows
    successful = []
    for width in (4, 8):
        try:
            successful.append((width, rows_at_width(width)))
        except (ValueError, struct.error, UnicodeDecodeError):
            pass
    if len(successful) != 1:
        raise ValueError('IES number width is ambiguous or unsupported')
    width, rows = successful[0]
    return {'name': raw[:64].split(b'\0')[0].decode('ascii'), 'version': version,
            'sha256': hashlib.sha256(raw).hexdigest(), 'number_width': width,
            'schema': schema, 'rows': rows}
