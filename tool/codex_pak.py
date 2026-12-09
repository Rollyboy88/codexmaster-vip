#!/usr/bin/env python3
"""CODEXMASTER pak tool: compile BGMI Lua, unpack/inspect, inject, verify.

Uses the local pak-format library (Tools.py) for the container crypto; the
Lua 5.3 -> BGMI custom bytecode conversion lives in lua53_custom.py.
"""
import argparse, importlib.util, os, shutil, subprocess, sys, tempfile
from pathlib import Path, PurePath

HERE = Path(__file__).resolve().parent
DEFAULT_TOOLS = "/storage/emulated/0/Download/NADEEM/NDEEM_TOOL_OPEN SOURCE DECOMPILE /MASTER 4.7 TOOL/PVTTOOLMASTER/Tools.py"
ENTRY = "Content/Lua/GameLua/Mod/BRMod/Gameplay/Core/BRPlayerCharacterBase.lua"

sys.path.insert(0, str(HERE))
import lua53_custom as L


def load_paktools(path=None):
    path = Path(path or os.environ.get("CODEX_PAKTOOLS", DEFAULT_TOOLS))
    if not path.exists():
        raise SystemExit(f"pak library not found: {path}\nset CODEX_PAKTOOLS=/path/to/Tools.py")
    spec = importlib.util.spec_from_file_location("codex_pakformat", path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def compile_lua(src, out):
    src, out = Path(src), Path(out)
    with tempfile.NamedTemporaryFile(suffix=".luac", delete=False) as t:
        tmp = t.name
    try:
        r = subprocess.run(["luac5.3", "-s", "-o", tmp, str(src)], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"luac5.3 failed:\n{r.stderr}")
        std = Path(tmp).read_bytes()
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    proto = L.parse_std(std)
    custom = L.to_custom(proto)
    # byte-exact round trip proof
    assert L.to_std(L.parse_custom(custom)) == std, "Lua bytecode round-trip failed"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(custom)
    print(f"compiled {src} -> {out} ({len(custom)} bytes, {len(proto['ins'])} ins, {len(proto['subs'])} protos)")


def cmd_info(args):
    m = load_paktools(args.paktools)
    pak = m.TencentPakFile(Path(args.pak))
    print(f"pak      : {args.pak}")
    print(f"version  : {pak._pak_info.version}  mount: {pak._mount_point}")
    print(f"entries  : {len(pak._files)}")
    for dp, fs in pak._index.items():
        for name, e in fs.items():
            fp = (PurePath(dp) / name).as_posix()
            print(f"  {fp}  size={e.uncompressed_size} cmp={e.compression_method} enc={e.encryption_method}")


def cmd_extract(args):
    m = load_paktools(args.paktools)
    pak = m.TencentPakFile(Path(args.pak))
    want = args.entry.replace("\\", "/")
    for dp, fs in pak._index.items():
        for name, e in fs.items():
            fp = (PurePath(dp) / name).as_posix()
            if fp.lower() == want.lower():
                raw = m._extract_entry_plaintext(pak, e, PurePath(fp))
                if args.plain:
                    raw = L.to_std(L.parse_custom(raw))
                Path(args.out).write_bytes(raw)
                print(f"extracted {fp} -> {args.out} ({len(raw)} bytes)")
                return
    raise SystemExit(f"entry not found: {want}")


def cmd_inject(args):
    m = load_paktools(args.paktools)
    base = Path(args.base)
    out = Path(args.out)
    custom = Path(args.bin).read_bytes() if args.bin else None
    if custom is None:
        tmp = out.with_suffix(".tmp.bytecode")
        compile_lua(args.source, tmp)
        custom = tmp.read_bytes()
        tmp.unlink()
    # sanity: must be a parseable game chunk
    proto = L.parse_custom(custom)
    assert proto["ins"], "empty bytecode"

    entry = (args.entry or ENTRY).replace("\\", "/")
    with tempfile.TemporaryDirectory() as td:
        edit = Path(td) / "EDIT"
        target = edit / entry
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(custom)
        pak = m.TencentPakFile(base)
        out.parent.mkdir(parents=True, exist_ok=True)
        m.inject_edit_files(pak, edit, str(out), protect_new=False)
    # verify
    pak2 = m.TencentPakFile(out)
    ok = False
    for dp, fs in pak2._index.items():
        for name, e in fs.items():
            fp = (PurePath(dp) / name).as_posix()
            if fp.lower() == entry.lower():
                got = m._extract_entry_plaintext(pak2, e, PurePath(fp))
                ok = got == custom
                print(f"entry    : {fp}  size={len(got)}  enc={e.encryption_method} cmp={e.compression_method}")
    print(f"verify   : {'OK (byte-identical)' if ok else 'MISMATCH'}")
    print(f"output   : {out}  ({out.stat().st_size} bytes)")
    if not ok:
        raise SystemExit(1)


def cmd_compile(args):
    compile_lua(args.source, args.out)


def cmd_verify(args):
    m = load_paktools(args.paktools)
    pak = m.TencentPakFile(Path(args.pak))
    want = args.entry.replace("\\", "/")
    expect = Path(args.expect).read_bytes()
    for dp, fs in pak._index.items():
        for name, e in fs.items():
            fp = (PurePath(dp) / name).as_posix()
            if fp.lower() == want.lower():
                got = m._extract_entry_plaintext(pak, e, PurePath(fp))
                print(f"size {len(got)} / expected {len(expect)}  match={got == expect}")
                return 0 if got == expect else 1
    raise SystemExit("entry not found")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--paktools", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("info"); p.add_argument("pak"); p.set_defaults(fn=cmd_info)
    p = sub.add_parser("extract"); p.add_argument("pak"); p.add_argument("--entry", default=ENTRY); p.add_argument("--out", required=True); p.add_argument("--plain", action="store_true"); p.set_defaults(fn=cmd_extract)
    p = sub.add_parser("compile"); p.add_argument("source"); p.add_argument("out"); p.set_defaults(fn=cmd_compile)
    p = sub.add_parser("inject"); p.add_argument("--base", required=True); p.add_argument("--source"); p.add_argument("--bin"); p.add_argument("--entry", default=ENTRY); p.add_argument("--out", required=True); p.set_defaults(fn=cmd_inject)
    p = sub.add_parser("verify"); p.add_argument("--pak", required=True); p.add_argument("--entry", default=ENTRY); p.add_argument("--expect", required=True); p.set_defaults(fn=cmd_verify)
    a = ap.parse_args()
    sys.exit(a.fn(a) or 0)


if __name__ == "__main__":
    main()
