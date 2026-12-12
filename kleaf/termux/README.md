# Native Termux (aarch64 / Bionic) Kleaf host support

Target baseline: AOSP `kernel/build` `49c23544dbfb75daa8adef329cb0d01b84d2a6ab`
(`common-android16-6.12` / `main-kernel-2025`).

## What is changed vs upstream

- Registers `termux_hermetic_toolchain` (`host_termux` platform, Bionic libc constraint)
  backed by `//termux_host/native:native_hermetic` instead of Linux x86 prebuilts.
- Uses the Termux `llvm-rust-system` NDK r30 / Clang 24 / LLD 24 / rustc 1.102 toolchain
  (`--user_clang_toolchain`) and translates ACK AutoFDO flags for rustc 1.102.
- Links Bionic host Kbuild helpers against Termux `libdw` / `libelf` / `libssl` / `libz` headers and libraries,
  redirects `build/kernel/build-tools/sysroot` to the NDK sysroot, generates the root `termux_host/BUILD.bazel`
  toolchain registrations, adds the `linux/eventpoll.h` `__poll_t` bridge and `-Dbcmp=memcmp` for Kconfig host probes.
- Uses native `depmod` / `modinfo` from the `kmod` package and `pahole` from `dwarves`.
- Handles Bionic shell differences (`bash scripts/config`, `workspace_status_common.sh` shebang).

## Host packages required

- `llvm-rust-system` 24.0.0git+rust1.102.0+mold3.0.0-24 (includes NDK r30-beta2):
  https://github.com/Gong-Mi/termux-llvm-rust-mold/releases/tag/v24.0.0git-rust1.102.0-mold3.0.0-24
  (128 MiB split pre-release; download all `.part-*` files and run `merge-and-install.sh`)
- `kmod` 34.2-1 (native `depmod` / `modinfo`):
  https://github.com/Gong-Mi/termux-llvm-rust-mold/releases/tag/kmod-34.2-1
- Termux / TUR packages: `bazel8`, `openjdk-21`, `dwarves`, `rust-bindgen`, `dtc`,
  `bc`, `bison`, `flex`, `m4`, `openssl-tool`, `lz4`, `xz-utils`, `zip`, `unzip`,
  `libarchive`, `termux-exec`, `python`, `clang`.

## Usage

From the workspace root after `repo sync`:

```sh
python3 build/kernel/kleaf/termux/setup_host.py
build/kernel/kleaf/termux/bazel.sh query //common:kernel_aarch64_dist
build/kernel/kleaf/termux/bazel.sh build //common:kernel_aarch64_dist
```

Environment overrides: `PREFIX`, `ANDROID_NDK_HOME`, `JAVA_HOME`, `JOBS`,
`KLEAF_BAZEL_OUT`, `KLEAF_REPO_CACHE`, `KLEAF_BCR`, `KLEAF_OFFLINE=1`.
