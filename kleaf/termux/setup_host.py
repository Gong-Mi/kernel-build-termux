#!/usr/bin/env python3
"""Stage Termux Bionic host providers for an AOSP Kleaf workspace.

Run from anywhere after `repo sync`:
    python3 build/kernel/kleaf/termux/setup_host.py

Generates (inside the workspace only, never installs into $PREFIX):
    termux_host/{native,libs,rust,bindgen}
    prebuilts/ndk-termux-r30-beta2 -> $PREFIX/opt/android-ndk
    prebuilts/kernel-build-tools/bazel/linux-x86_64/bazel -> $PREFIX/bin/bazel-8.9.0
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[4]
P = Path(os.environ.get("PREFIX", "/data/data/com.termux/files/usr"))
NDK = Path(os.environ.get("ANDROID_NDK_HOME", str(P / "opt/android-ndk")))
HOST_TOOLS = [
    "avbtool", "awk", "basename", "bash", "bc", "bison", "blk_alloc_to_base_fs",
    "build_image", "build_super_image", "bzcat", "bzip2", "cat", "certify_bootimg",
    "chmod", "cmp", "comm", "cp", "cpio", "cut", "date", "dd", "diff", "dirname",
    "dtc", "du", "e2fsck", "e2fsdroid", "echo", "egrep", "env", "expr", "fec",
    "find", "flock", "flex", "getconf", "grep", "gzip", "head", "hostname", "id",
    "img2simg", "install", "ln", "lpmake", "ls", "lz4", "m4", "make", "md5sum",
    "mkdir", "mkdtboimg", "mkdtimg", "mke2fs", "mkfs.erofs", "mkuserimg_mke2fs",
    "mktemp", "modinfo", "depmod", "mount", "mv", "nproc", "od", "openssl",
    "pahole", "paste", "perl", "pgrep", "pigz", "pkill", "ps", "pwd", "python",
    "python3", "readlink", "realpath", "rm", "rmdir", "rsync", "sed", "seq",
    "setsid", "sh", "sha1sum", "sha256sum", "sha512sum", "simg2img", "sleep",
    "sort", "stat", "stg", "stgdiff", "swig", "tail", "tar", "tee", "test",
    "timeout", "touch", "tr", "true", "truncate", "tune2fs", "ufdt_apply_overlay",
    "umount", "uname", "uniq", "unix2dos", "unshare", "unzip", "wc", "which",
    "whoami", "xargs", "xxd", "xz", "xzcat", "zip", "zipinfo",
]


def write_exec(path: Path, text: str) -> None:
    if path.is_symlink() or path.exists():
        path.unlink()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(0o755)


def link_to(dest: Path, src: Path) -> None:
    if not src.exists():
        raise SystemExit(f"missing required input: {src}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_symlink() or dest.exists():
        if dest.is_symlink() and os.readlink(dest) == str(src):
            return
        dest.unlink()
    dest.symlink_to(src)


def setup_ndk_and_bazel() -> None:
    clang = NDK / "toolchains/llvm/prebuilt/linux-x86_64/bin/clang"
    if not clang.is_file():
        raise SystemExit(
            f"NDK clang not found at {clang}; install llvm-rust-system from "
            "https://github.com/Gong-Mi/termux-llvm-rust-mold/releases"
        )
    link_to(ROOT / "prebuilts/ndk-termux-r30-beta2", NDK)
    link_to(ROOT / "build/kernel/build-tools/sysroot", NDK / "toolchains/llvm/prebuilt/linux-x86_64/sysroot")
    bazel = P / "bin/bazel-8.9.0"
    if not bazel.exists():
        bazel = P / "bin/bazel"
    if bazel.exists():
        link_to(ROOT / "prebuilts/kernel-build-tools/bazel/linux-x86_64/bazel", bazel)


def setup_libs() -> None:
    ndk_inc = NDK / "toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/include"
    elf_h = P / "lib/zig/lib/libc/musl/include/elf.h"
    if not elf_h.is_file():
        elf_h = P / "include/elf.h"
    inputs = {
        "include/ndk-host-first/linux/in.h": ndk_inc / "linux/in.h",
        "include/kbuild-host-elf/elf.h": elf_h,
        "include/sorttable-only/elf.h": elf_h,
        "include/selinux-kernel-uapi/linux/capability.h": ROOT / "common/include/uapi/linux/capability.h",
        "include/selinux-kernel-uapi/linux/socket.h": ROOT / "common/include/uapi/linux/socket.h",
        "include/dwarf.h": P / "include/dwarf.h",
        "include/elfutils/libdw.h": P / "include/elfutils/libdw.h",
        "include/elfutils/libdwfl.h": P / "include/elfutils/libdwfl.h",
        "include/gelf.h": P / "include/gelf.h",
        "include/libelf.h": P / "include/libelf.h",
        "include/openssl": P / "include/openssl",
        "include/zconf.h": P / "include/zconf.h",
        "include/zlib.h": P / "include/zlib.h",
        "lib/libcrypto.so": P / "lib/libcrypto.so",
        "lib/libdw.so": P / "lib/libdw.so",
        "lib/libelf.so": P / "lib/libelf.so",
        "lib/libssl.so": P / "lib/libssl.so",
        "lib/libz.so": P / "lib/libz.so",
    }
    base = ROOT / "termux_host/libs"
    for rel, src in inputs.items():
        link_to(base / rel, src)
    eventpoll = base / "include/linux/eventpoll.h"
    eventpoll.parent.mkdir(parents=True, exist_ok=True)
    eventpoll.write_text("""/* Host-only bridge: the ACK tools/ copy of linux/types.h omits the
 * __poll_t typedef required by the Bionic NDK's EPOLL* definitions.
 * Keep the actual event mask values and structures in the NDK header. */
#ifndef KLEAF_TERMUX_HOST_LINUX_EVENTPOLL_H
#define KLEAF_TERMUX_HOST_LINUX_EVENTPOLL_H
#include <linux/types.h>
#if defined(__ANDROID__) && defined(_TOOLS_LINUX_TYPES_H_) && !defined(__KERNEL__)
typedef unsigned __bitwise __poll_t;
#endif
#include_next <linux/eventpoll.h>
#endif
""")
    (base / "BUILD.bazel").write_text(
        'load("@rules_cc//cc:defs.bzl", "cc_library")\n'
        'cc_library(name = "host_libs", srcs = glob(["lib/*.so"]), hdrs = glob(["include/**"]), '
        'includes = ["include"], visibility = ["//visibility:public"])\n'
    )


def setup_root_package() -> None:
    (ROOT / "termux_host/BUILD.bazel").write_text(f"""load("@rules_python//python:defs.bzl", "py_runtime")
load("@rules_python//python:py_exec_tools_toolchain.bzl", "py_exec_tools_toolchain")
load("@rules_python//python:py_runtime_pair.bzl", "py_runtime_pair")

py_runtime(
    name = "termux_python",
    interpreter_path = "{P}/bin/python3",
    stub_shebang = "#!{P}/bin/python3",
    python_version = "PY3",
)
py_runtime_pair(name = "termux_pair", py3_runtime = ":termux_python")
py_exec_tools_toolchain(name = "termux_pyexec_impl", exec_interpreter = None)

toolchain(
    name = "python_runtime",
    exec_compatible_with = ["@platforms//cpu:aarch64"],
    toolchain = ":termux_pair",
    toolchain_type = "@rules_python//python:toolchain_type",
)
toolchain(
    name = "python_exec",
    exec_compatible_with = ["@platforms//cpu:aarch64"],
    toolchain = ":termux_pyexec_impl",
    toolchain_type = "@rules_python//python:exec_tools_toolchain_type",
)
toolchain(
    name = "ndk_android_arm",
    exec_compatible_with = ["@platforms//cpu:aarch64"],
    target_compatible_with = ["@platforms//os:android", "@platforms//cpu:arm"],
    toolchain = "@kleaf_clang_toolchain//:1_user_android_arm_clang_toolchain_cc_toolchain",
    toolchain_type = "@bazel_tools//tools/cpp:toolchain_type",
)
toolchain(
    name = "ndk_android_arm64",
    exec_compatible_with = ["@platforms//cpu:aarch64"],
    target_compatible_with = ["@platforms//os:android", "@platforms//cpu:aarch64"],
    toolchain = "@kleaf_clang_toolchain//:1_user_android_arm64_clang_toolchain_cc_toolchain",
    toolchain_type = "@bazel_tools//tools/cpp:toolchain_type",
)
""")


def setup_rust_and_bindgen() -> None:
    rust = ROOT / "termux_host/rust"
    write_exec(rust / "rustc", f"""#!{P}/bin/bash
# Translate ACK AutoFDO spellings for native rustc 1.102 / LLVM 24; never drop flags.
args=()
for arg in "$@"; do
    case $arg in
        -Zdebug-info-for-profiling) arg=-Zdebuginfo-for-profiling ;;
        -Zprofile-sample-use=*) arg="-Cprofile-sample-use=${{arg#*=}}" ;;
        -Cllvm-args=-split-machine-functions) arg=-Cllvm-args=-function-splitting=all ;;
    esac
    args+=("$arg")
done
exec {P}/bin/rustc "${{args[@]}}"
""")
    write_exec(rust / "rustfmt", f'#!/system/bin/sh\nexec {P}/bin/rustfmt "$@"\n')
    write_exec(rust / "rustdoc", f'#!/system/bin/sh\nexec {P}/bin/rustdoc "$@"\n')
    (rust / "BUILD.bazel").write_text(
        'filegroup(name = "binaries", srcs = ["rustc", "rustfmt", "rustdoc"], visibility = ["//visibility:public"])\n'
    )
    bindgen = ROOT / "termux_host/bindgen"
    write_exec(bindgen / "bin/bindgen", f'#!/system/bin/sh\nexport LIBCLANG_PATH={P}/lib\nexec {P}/bin/bindgen "$@"\n')
    (bindgen / "BUILD.bazel").write_text(
        'exports_files(["bin/bindgen"], visibility = ["//visibility:public"])\n'
    )


def is_native_aarch64(path: Path) -> bool:
    try:
        with path.open("rb") as f:
            h = f.read(64)
    except OSError:
        return False
    if h[:4] == b"\x7fELF":
        return len(h) >= 20 and struct.unpack_from("<H", h, 18)[0] == 183
    if h[:2] == b"#!":
        interp = h.splitlines()[0][2:].strip().split()[0].decode(errors="replace")
        if interp == "/usr/bin/env":
            parts = h.splitlines()[0].split()
            return len(parts) > 2 and shutil.which(parts[2].decode()) is not None
        return os.access(interp, os.X_OK)
    return False


def setup_native_tools() -> None:
    dest = ROOT / "termux_host/native"
    providers = dest / "providers"
    mapping: dict[str, str] = {}
    missing: list[str] = []
    for name in HOST_TOOLS:
        if name in ("depmod", "modinfo"):
            real = P / "bin" / name
            if not real.is_file():
                missing.append(f"{name} (install kmod from termux-llvm-rust-mold release kmod-34.2-1)")
                continue
            write_exec(providers / name, f'#!/system/bin/sh\nunset LD_LIBRARY_PATH LD_PRELOAD\nexec {real} "$@"\n')
        else:
            real = next((c for c in (P / "bin" / name, P / "sbin" / name, Path("/system/bin") / name,
                                     ROOT / "prebuilts/kernel-build-tools/termux/bin" / name)
                         if c.is_file() and os.access(c, os.X_OK)), None)
            if real is None:
                # Optional image/certification helpers are only needed by optional dist targets.
                if name in {"blk_alloc_to_base_fs", "build_image", "build_super_image", "e2fsdroid",
                            "fec", "img2simg", "lpmake", "mkdtimg", "mkfs.erofs", "mkuserimg_mke2fs",
                            "simg2img", "stg", "stgdiff", "swig", "ufdt_apply_overlay", "unix2dos"}:
                    continue
                missing.append(name)
                continue
            preenv = ""
            args = ""
            if name == "make" and (P / "lib/libtermux-exec.so").exists():
                preenv += f'export LD_PRELOAD="${{LD_PRELOAD:-{P}/lib/libtermux-exec.so}}"\n'
            if name == "tar":
                preenv += "export TAR_OPTIONS='--mtime=@0 --owner=0 --group=0 --numeric-owner --sort=name'\n"
            if name == "rsync":
                args = " --no-group"
            write_exec(providers / name, f'#!/system/bin/sh\n{preenv}exec {real}{args} "$@"\n')
        mapping[f"providers/{name}"] = name
    if missing:
        raise SystemExit("missing required native host tools: " + ", ".join(missing))
    (dest / "BUILD.bazel").write_text(
        'load("//build/kernel/kleaf:hermetic_tools.bzl", "hermetic_tools")\n'
        "hermetic_tools(\n    name = \"native_hermetic\",\n    symlinks = "
        + json.dumps(mapping, indent=4, sort_keys=True)
        + ',\n    visibility = ["//visibility:public"],\n)\n'
    )


def setup_py3_cmd() -> None:
    # Bazel's legacy python toolchain expects an ELF interpreter at this label path.
    candidates = sorted((P / "include").glob("python3.*"))
    inc = next((d for d in candidates if (d / "Python.h").is_file()), None)
    lib = next((p for v in ("3.14", "3.13", "3.12", "3.11")
                if (p := P / "lib" / f"libpython{v}.so").is_file()), None)
    if inc is None or lib is None:
        print("warning: Python dev headers not found; skipping py3-cmd ELF build", file=sys.stderr)
        return
    src = "#include <Python.h>\nint main(int argc, char **argv) { return Py_BytesMain(argc, argv); }\n"
    with tempfile.TemporaryDirectory() as tmp:
        c = Path(tmp) / "py3-cmd.c"
        out = Path(tmp) / "py3-cmd"
        c.write_text(src)
        subprocess.run(
            [str(P / "bin/clang"), f"-I{inc}", str(c), str(lib),
             f"-Wl,-rpath,{P}/lib", "-o", str(out)],
            check=True,
        )
        for sub in ("linux-x86", "linux_musl-x86"):
            dest = ROOT / "prebuilts/build-tools" / sub / "bin/py3-cmd"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(out, dest)


def setup_zlib_bcr() -> None:
    dest = ROOT / "external/zlib-bcr-1.3.1"
    if dest.exists():
        return
    bcr_mod = ROOT / "external/bazelbuild-bazel-central-registry/modules/zlib/1.3.1.bcr.5"
    meta = json.loads((bcr_mod / "source.json").read_text())
    urls = [
        "https://zlib.net/fossils/zlib-1.3.1.tar.gz",
        meta["url"],
    ]
    cache = ROOT / ".termux-bazel/downloads"
    cache.mkdir(parents=True, exist_ok=True)
    tarball = cache / "zlib-1.3.1.tar.gz"
    want = meta["integrity"].removeprefix("sha256-").removeprefix("sha256:")
    import base64
    import hashlib
    import tarfile
    import urllib.request

    def digest(p: Path) -> str:
        with p.open("rb") as f:
            return base64.b64encode(hashlib.file_digest(f, "sha256").digest()).decode()

    if not tarball.is_file() or digest(tarball) != want:
        part = tarball.with_suffix(".part")
        for url in urls:
            try:
                urllib.request.urlretrieve(url, part)
                if part.is_file() and digest(part) == want:
                    os.replace(part, tarball)
                    break
            except OSError as exc:
                print(f"warning: fetch {url} failed: {exc}", file=sys.stderr)
            finally:
                part.unlink(missing_ok=True)
        if not tarball.is_file() or digest(tarball) != want:
            raise SystemExit(
                f"zlib-1.3.1.tar.gz unavailable or SHA-256 mismatch; place the verified "
                f"tarball at {tarball} (expected sha256 base64 {want})"
            )
    stage = ROOT / ".termux-bazel/bcr-dist"
    if stage.exists():
        shutil.rmtree(stage)
    stage.mkdir(parents=True)
    with tarfile.open(tarball) as tf:
        tf.extractall(stage, filter="data")
    extracted = stage / meta["strip_prefix"]
    for name in meta.get("patches", {}):
        subprocess.run(["patch", "-p0", "-d", str(extracted), "-i", str(bcr_mod / "patches" / name)], check=True)
    link_to(dest, extracted)


def main() -> None:
    if not (ROOT / "build/kernel/BUILD.bazel").is_file():
        raise SystemExit(f"unexpected workspace root: {ROOT}")
    setup_zlib_bcr()
    setup_ndk_and_bazel()
    setup_libs()
    setup_root_package()
    setup_rust_and_bindgen()
    setup_native_tools()
    setup_py3_cmd()
    print(f"Termux host providers staged in {ROOT}")


if __name__ == "__main__":
    main()
