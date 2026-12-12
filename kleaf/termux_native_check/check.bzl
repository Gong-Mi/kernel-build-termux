load("//build/kernel/kleaf/impl:hermetic_toolchain.bzl", "hermetic_toolchain")

def _action(ctx):
    ht=hermetic_toolchain.get(ctx)
    out=ctx.actions.declare_file('native-host-proof.txt')
    script=ht.setup+'''\nset -eu
out="$1"; dir="$PWD/${out%/*}/native-tool-work"; mkdir -p "$dir"; cd "$dir"
test "$(uname -m)" = aarch64
case "$PATH" in */termux_host/native/native_hermetic) ;; *) printf 'unexpected hermetic PATH: %s\\n' "$PATH" >&2; exit 90;; esac
if command -v termux_kleaf_missing_negative >/dev/null 2>&1; then exit 91; fi
printf 'all:\\n\\t@printf "%%s\\\\n" native > hello\\n' > Makefile
make --no-print-directory
rsync hello copied
tar -cf archive.tar copied
gzip -c archive.tar > archive.tar.gz
mkdir extracted; gzip -dc archive.tar.gz | tar -C extracted -xf -
cmp hello extracted/copied; test "$(python3 -c 'print(3 * 7)')" = 21
{ printf 'uname='; uname -m; printf 'tool_path=%s\\n' "$PATH"; sha256sum hello extracted/copied; printf 'unprovided_tool_not_found=PASS\\n'; } > "$OLDPWD/$out"
'''
    ctx.actions.run(executable='/data/data/com.termux/files/usr/bin/bash',arguments=['-c',script,'host-check',out.path],inputs=ht.deps,outputs=[out],mnemonic='Arm64KleafHermeticCheck')
    return [DefaultInfo(files=depset([out]))]

native_host_check=rule(implementation=_action,toolchains=[hermetic_toolchain.type])
