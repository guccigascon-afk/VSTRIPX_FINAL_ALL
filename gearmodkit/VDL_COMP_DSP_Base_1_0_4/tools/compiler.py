"""Portable C/C++ compiler; discover Visual Studio without changing the user's shell."""
from pathlib import Path
import functools, os, shutil, subprocess, tempfile

def _oem():
    """Console (OEM) code page: cmd.exe and vswhere write to a pipe in it, not in the ANSI page Python's text=True assumes (accents in USERPROFILE/PATH got mangled)."""
    try:
        import ctypes
        return 'cp%d' % ctypes.windll.kernel32.GetOEMCP()
    except Exception:
        import locale
        return locale.getpreferredencoding(False)

def ascii_tmp_base(d, fallback=None):
    """MSVC `cl` makes its linker response file in %TMP% with ANSI APIs: a TMP with letters outside the ANSI code page (Vietnamese user name) fails with D8018. Non-ASCII base -> an ASCII dir (C:\\gmk_tmp on Windows)."""
    if str(d).isascii(): return d
    fb = fallback or (os.path.join(os.environ.get('SystemDrive', 'C:') + os.sep, 'gmk_tmp') if os.name == 'nt' else '/tmp')
    os.makedirs(fb, exist_ok=True)
    return fb

def exec_tmp():
    """Temp dir base that can run code: $TMPDIR / system temp unless it is mounted noexec, else the current directory."""
    d = ascii_tmp_base(tempfile.gettempdir())
    try:
        if hasattr(os, 'statvfs') and os.statvfs(d).f_flag & getattr(os, 'ST_NOEXEC', 8): return os.getcwd()
    except OSError: pass
    return d

@functools.lru_cache(maxsize=1)
def toolchain():
    env = dict(os.environ)
    find = lambda names: next((shutil.which(n) for n in names if n and shutil.which(n)), None)
    # Windows: Visual Studio first (it also builds the VST3); clang/g++ only when there is no Visual Studio
    compiler = find([env.get('CXX',''),'cl'] + ([] if os.name == 'nt' else ['clang++','g++','c++']))
    if not compiler and os.name == 'nt':
        where = Path(env.get('ProgramFiles(x86)',r'C:\Program Files (x86)'))/'Microsoft Visual Studio/Installer/vswhere.exe'
        if where.is_file():
            p = subprocess.run([str(where),'-latest','-products','*','-requires','Microsoft.VisualStudio.Component.VC.Tools.x86.x64','-property','installationPath'],capture_output=True,check=True)
            vs = p.stdout.decode(_oem(),'replace').strip()
            if vs:
                script = Path(vs)/'Common7/Tools/VsDevCmd.bat'
                command = f'call "{script}" -no_logo -arch=x64 -host_arch=x64 >nul && set'
                # cmd.exe does not use the MS CRT argv quoting rules. Pass its fixed command line
                # as a string so the quotes around a Visual Studio path with spaces survive intact.
                cmdline = subprocess.list2cmdline([env.get('COMSPEC','cmd.exe')])+' /d /s /c "'+command+'"'
                p = subprocess.run(cmdline,capture_output=True,check=True)
                for line in p.stdout.decode(_oem(),'replace').splitlines():
                    if '=' in line and not line.startswith('='):
                        key,value=line.split('=',1)
                        for existing in list(env):
                            if existing.upper()==key.upper():del env[existing]
                        env[key]=value
                compiler=shutil.which('cl',path=next((v for k,v in env.items() if k.upper()=='PATH'),''))
    compiler = compiler or find(['clang++','g++','c++'])
    if not compiler:raise RuntimeError('Missing C++ compiler. Windows: install Visual Studio C++ workload; macOS: Xcode command-line tools; Linux: g++. Capture analysis does not need a compiler.')
    return compiler,env

def compile_cpp(source,out,include,shared=False,extra=()):
    c,env=toolchain();source=Path(source).resolve();out=Path(out).resolve();out.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=exec_tmp()) as td:
        if Path(c).stem.lower() in ('cl','clang-cl'):
            lang=['/TC','/std:c17'] if source.suffix.lower()=='.c' else ['/std:c++17','/EHsc']
            cmd=[c,'/nologo','/O2','/DNOMINMAX',*lang,*['/I'+str(Path(p).resolve()) for p in include],str(source),'/Fo:'+str(Path(td)/'unit.obj')]
            cmd+=['/LD','/link','/OUT:'+str(out)] if shared else ['/Fe:'+str(out)]
        else:
            cmd=[c,'-O2',*([] if source.suffix.lower()=='.c' else ['-std=c++17']),*((['-shared'] if os.name == 'nt' else ['-shared','-fPIC','-fvisibility=hidden']) if shared else []),*['-I'+str(Path(p).resolve()) for p in include],str(source),'-o',str(out)]
        cmd+=list(extra)
        if Path(c).stem.lower() in ('cl','clang-cl'): env = {**env, 'TEMP': td, 'TMP': td}
        p=subprocess.run(cmd,cwd=td,env=env,capture_output=True,text=True,encoding=_oem() if Path(c).stem.lower() in ('cl','clang-cl') else 'utf-8',errors='replace')
        if p.returncode:raise RuntimeError(p.stdout+p.stderr)
    return out
