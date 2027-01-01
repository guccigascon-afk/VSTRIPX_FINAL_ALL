#!/usr/bin/env python3
"""bundle_runtime.py — Generate canonical single-header templates/gmk_dk_runtime.h from templates/dk_rt/*.h.

Usage:
  python3 -I gearmodkit/kit/tools/bundle_runtime.py           # regenerate templates/gmk_dk_runtime.h
  python3 -I gearmodkit/kit/tools/bundle_runtime.py --check   # exit 1 if bundle differs from dk_rt/*.h
  python3 -I gearmodkit/kit/tools/bundle_runtime.py --sync    # regenerate and sync to all vendored repo copies
"""
import hashlib
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(KIT))
PARTS_DIR = os.path.join(KIT, 'templates', 'dk_rt')
OUT_PATH = os.path.join(KIT, 'templates', 'gmk_dk_runtime.h')

VENDORED_COPIES = (
    os.path.join('mp573_gate', 'dsp', 'MP573DK', 'Source', 'gmk_dk_runtime.h'),
    os.path.join('mp573_gate', 'dsp', 'source', 'gmk_dk_runtime.h'),
    os.path.join('vstripx_src', 'source', 'mp573', 'gmk_dk_runtime.h'),
)


def build_bundle_bytes():
    names = sorted(f for f in os.listdir(PARTS_DIR) if f.endswith('.h'))
    if not names:
        raise RuntimeError(f'No .h files found in {PARTS_DIR}')
    chunks = []
    for fn in names:
        with open(os.path.join(PARTS_DIR, fn), 'rb') as f:
            chunks.append(f.read())
    return b''.join(chunks)


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    root = REPO
    if '--root' in args:
        ri = args.index('--root')
        if ri + 1 >= len(args) or not args[ri + 1] or args[ri + 1].startswith('--'):
            print('FAIL bundle_runtime: --root needs a directory argument', file=sys.stderr)
            return 1
        root = args[ri + 1]
        if not os.path.isdir(root):
            print(f'FAIL bundle_runtime: --root {root}: no such directory', file=sys.stderr)
            return 1
        del args[ri:ri + 2]
    unknown = [a for a in args if a not in ('--check', '--sync')]
    if unknown:
        print('FAIL bundle_runtime: unknown argument(s): ' + ', '.join(unknown), file=sys.stderr)
        return 2
    do_check = '--check' in args
    do_sync = '--sync' in args
    try:
        data = build_bundle_bytes()
    except OSError as e:
        print(f'FAIL bundle_runtime: {e}', file=sys.stderr)
        return 1
    h_new = hashlib.sha256(data).hexdigest()

    if do_check:
        if not os.path.isfile(OUT_PATH):
            print(f'FAIL bundle_runtime: missing {OUT_PATH}', file=sys.stderr)
            return 1
        try:
            with open(OUT_PATH, 'rb') as f:
                cur = f.read()
        except (OSError, RuntimeError) as e:
            print(f'FAIL bundle_runtime: {e}', file=sys.stderr)
            return 1
        if cur != data:
            print(f'FAIL bundle_runtime: {OUT_PATH} out of sync with dk_rt/*.h', file=sys.stderr)
            return 1
        stale = []
        for rel in VENDORED_COPIES:
            dst = os.path.join(root, rel)
            if os.path.isfile(dst):
                try:
                    with open(dst, 'rb') as f:
                        vcur = f.read()
                except (OSError, RuntimeError) as e:
                    print(f'FAIL bundle_runtime: {e}', file=sys.stderr)
                    return 1
                if vcur.replace(b'\r\n', b'\n') != data.replace(b'\r\n', b'\n'):      # a CRLF checkout is the same header
                    stale.append(rel)
        if stale:
            print('FAIL bundle_runtime: stale vendored copy(ies): ' + ', '.join(stale), file=sys.stderr)
            return 1
        print(f'bundle_runtime check: PASS (sha256 {h_new[:12]})')
        return 0

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=os.path.dirname(OUT_PATH), delete=False) as tf:
            tmp_path = tf.name
            tf.write(data)
        os.replace(tmp_path, OUT_PATH)
        tmp_path = None
    except (OSError, RuntimeError) as e:
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        print(f'FAIL bundle_runtime: {e}', file=sys.stderr)
        return 1
    print(f'bundled {OUT_PATH} ({len(data)} bytes, sha256 {h_new[:12]})')

    if do_sync:
        for rel in VENDORED_COPIES:
            dst = os.path.join(root, rel)
            if os.path.isdir(os.path.dirname(dst)):
                try:
                    shutil.copy2(OUT_PATH, dst)
                except (OSError, RuntimeError) as e:
                    print(f'FAIL bundle_runtime: {e}', file=sys.stderr)
                    return 1
                print(f'synced -> {rel}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
