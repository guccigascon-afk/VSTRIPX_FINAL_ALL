#!/usr/bin/env python3
"""G14 / G17: `gmk.py doctor` prints a ready command for what a JUCE build needs, and only for what is missing.
The JUCE tag is one constant (gmk.core.JUCE_TAG) equal to JUCE_VERSION in ci.yml; a missing JUCE header package on Linux -> one apt line with the missing packages only; no Xvfb -> its apt line;
Highway headers not in the cache -> `gmk.py highway fetch`. Nothing missing -> none of these lines. S0 step 1 starts with doctor, S3 names highway fetch for tubes. Usage: test_doctor_env.py <gmk.py>."""
import os, re, shutil, subprocess, sys, tempfile
GMK = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools', 'gmk.py')
KIT = os.path.dirname(os.path.dirname(GMK)); sys.path.insert(0, os.path.dirname(GMK)); bad = 0
from gmk import admin, core, highway
# the CLI with the system include folder and the pinned Highway list replaced by the test's own
RUN = '''import sys, runpy; sys.path.insert(0, sys.argv[1])
from gmk import admin, highway
import os; admin.find_juce = lambda root: os.environ.get('JUCE_DIR'); admin.INCLUDE_DIRS = (sys.argv[2],); highway.FILES = {} if sys.argv[3] == 'hwy' else highway.FILES
sys.argv = ['gmk.py', 'doctor']; admin.cmd_doctor([])'''


def say(ok, name, o=''):
    global bad
    bad += not ok; print(f'{"PASS" if ok else "FAIL"} {name}' + ('' if ok else ' | ' + ' '.join(str(o).split())[-600:]))


def main():
    t = tempfile.mkdtemp(prefix='gmk_doc_'); j = lambda *p: os.path.join(t, *p)
    try:
        tag = getattr(core, 'JUCE_TAG', None); ci = os.path.join(KIT, '..', '..', '.github', 'workflows', 'ci.yml')
        if os.path.isfile(ci):
            with open(ci, encoding='utf-8') as f:
                ci_text = f.read()
            say(tag == re.search(r'JUCE_VERSION: "([^"]+)"', ci_text).group(1), 'JUCE_TAG = JUCE_VERSION of ci.yml', tag)
        else: print('NOT RUN: no ci.yml beside this kit (slim package)')
        heads = [h for h, _ in getattr(admin, 'JUCE_HEADERS', ())]
        full, lack, bins, empty = j('full'), j('lack'), j('bin'), j('empty')
        for h in heads:
            for d in (full, lack):
                if d == lack and ('Xrandr' in h or 'asoundlib' in h): continue
                os.makedirs(os.path.dirname(os.path.join(d, h)), exist_ok=True)
                with open(os.path.join(d, h), 'w'):
                    pass
        os.makedirs(bins); os.makedirs(empty)
        for b in ('Xvfb', 'pkg-config'):
            with open(os.path.join(bins, b), 'w') as f:
                f.write('#!/bin/sh\n')
            os.chmod(os.path.join(bins, b), 0o755)
        juce = j('JUCE'); os.makedirs(os.path.join(juce, 'modules', 'juce_core'))

        def doctor(inc, path, hwy, **env):
            e = {**os.environ, 'HOME': empty, 'USERPROFILE': empty, 'PATH': path, 'XDG_CACHE_HOME': empty, 'LOCALAPPDATA': empty, **env}; [e.pop(k, None) for k in ('GMK_HIGHWAY_DIR', 'JUCE_PATH', *({'JUCE_DIR'} - set(env)))]
            r = subprocess.run([sys.executable, '-X', 'utf8', '-I', '-c', RUN, os.path.dirname(GMK), inc, hwy], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=100, cwd=t, env=e)
            return r.returncode, r.stdout + r.stderr
        apt = lambda o: [set(l.split('install -y ', 1)[1].split()) for l in o.splitlines() if 'apt-get install -y ' in l and 'lib' in l.split('install -y ', 1)[1]]
        rc, o = doctor(empty, empty, '-')
        say(rc == 0 and f'git clone --depth 1 --branch {tag} https://github.com/juce-framework/JUCE' in o, 'no JUCE: the clone command carries the tag', o)
        say('gmk.py highway fetch' in o, 'no Highway headers: names highway fetch', o)
        rc, w = doctor(empty, empty, '-', GMK_PROBE_WINDOWS='1')
        say(rc == 0 and f'--branch {tag} ' in w and 'apt-get' not in w and 'highway fetch' in w, 'Windows: tag and highway fetch, no apt line', w)
        if sys.platform.startswith('linux'):
            say(len(apt(o)) == 1 and apt(o)[0] == {p for _, p in getattr(admin, 'JUCE_HEADERS', ())} | {'pkg-config'}, 'no header at all: ONE apt line with every package', o)
            say('netgen-lvs: sudo apt-get install -y netgen-lvs' in o, 'no netgen-lvs: its apt line (S1 compares two readings of the drawing)', o)
            say(re.search(r'xvfb: sudo apt-get install -y xvfb', o), 'no Xvfb: its apt line', o)
            rc, o = doctor(lack, bins, '-'); say(rc == 0 and apt(o) == [{'libasound2-dev', 'libxrandr-dev'}] and '- xvfb' not in o, 'two headers missing: only their two packages; Xvfb present: not named', o)
            say(getattr(admin, 'INCLUDE_DIRS', ('',))[0] == '/usr/include', 'default header folder')
        rc, o = doctor(full, bins, 'hwy', JUCE_DIR=juce)
        say(rc == 0 and not apt(o) and 'highway fetch' not in o and '- xvfb' not in o and '--branch' not in o and '- juce' not in o, 'control: nothing of these missing -> none of these lines', o)
        with open(os.path.join(KIT, 'stages', 'S0_init.md'), encoding='utf-8') as f:
            s0 = f.read()
        with open(os.path.join(KIT, 'stages', 'S3_dsp_oracle.md'), encoding='utf-8') as f:
            s3 = f.read()
        one = next((l for l in s0.splitlines() if l.startswith('1. ')), '')
        say(0 < one.find('gmk.py doctor') < one.find('gmk.py init'), 'S0 step 1: doctor before init', one)
        say(any('highway fetch' in l and 'TRIODE' in l and 'PENTODE' in l for l in s3.splitlines()), 'S3 names highway fetch for TRIODE/PENTODE')
    finally: shutil.rmtree(t, ignore_errors=True)
    sys.exit(1 if bad else 0)


if __name__ == '__main__': main()
