#!/data/data/com.termux/files/usr/bin/bash
# Bazel 8 launcher for native Termux Kleaf builds.
# Usage: build/kernel/kleaf/termux/bazel.sh {query|build|cquery|aquery|run|cc} [target] [flags]
set -euo pipefail

ROOT=$(cd -- "$(dirname -- "$0")/../../../.." && pwd)
P=${PREFIX:-/data/data/com.termux/files/usr}
NDK=${ANDROID_NDK_HOME:-"$P/opt/android-ndk"}
T="$NDK/toolchains/llvm/prebuilt/linux-x86_64"
JAVA_HOME=${JAVA_HOME:-"$P/lib/jvm/java-21-openjdk"}
BAZEL=${KLEAF_BAZEL:-"$P/bin/bazel-8.9.0"}
[ -x "$BAZEL" ] || BAZEL="$P/bin/bazel"

cmd=${1:-}
cc_probe=0
case "$cmd" in
  cc) cmd=build; cc_probe=1; shift ;;
  query|build|run|cquery|aquery|test|version) shift ;;
  *) printf 'Usage: %s {query|build|run|cquery|aquery|test|cc} [target] [flags]\n' "$0" >&2; exit 2 ;;
esac

[ -x "$T/bin/clang" ] || { printf 'NDK clang missing: %s\n' "$T/bin/clang" >&2; exit 1; }
[ -d "$ROOT/termux_host/native" ] || {
  printf 'Run: python3 %s/build/kernel/kleaf/termux/setup_host.py\n' "$ROOT" >&2; exit 1;
}

if [[ "$cc_probe" == 1 ]]; then
  resource=$("$T/bin/clang" -print-resource-dir)
  resource_major=${resource##*/}
  [[ "$resource_major" =~ ^[0-9]+$ ]] && [[ -d "$resource/include" ]] || exit 2
  set -- --platforms=//build/kernel/kleaf/impl:android_arm64 \
    "--copt=-resource-dir=external/+kernel_toolchain_ext+kleaf_clang_toolchain/lib/clang/$resource_major" "$@"
fi

cd -- "$ROOT"
export PREFIX="$P" HOME="$ROOT/.termux-bazel/home" TMPDIR="$ROOT/.termux-bazel/tmp"
export TEST_TMPDIR="$TMPDIR" XDG_CACHE_HOME="$ROOT/.termux-bazel/cache"
export JAVA_HOME PYTHONDONTWRITEBYTECODE=1
export PATH="$P/bin:/system/bin"
unset LD_LIBRARY_PATH LD_PRELOAD
mkdir -p "$HOME" "$TMPDIR" "$XDG_CACHE_HOME"

REGISTRY=${KLEAF_BCR:-"$ROOT/external/bazelbuild-bazel-central-registry"}
RCACHE=${KLEAF_REPO_CACHE:-"$ROOT/.termux-bazel/rcache"}
OUT_ROOT=${KLEAF_BAZEL_OUT:-"$ROOT/.termux-bazel/b8out"}

args=(
  --user_clang_toolchain="$T"
  --noexperimental_starlark_type_syntax
  --enable_bzlmod
  --lockfile_mode=off
  --repository_cache="$RCACHE"
  --registry="file://$REGISTRY"
)
if [[ "${KLEAF_OFFLINE:-0}" == 1 ]]; then
  args+=(--repository_disable_download)
fi
if [[ "$cmd" != query && "$cmd" != version ]]; then
  args+=(
    --jobs="${JOBS:-2}"
    --loading_phase_threads=1
    --shell_executable="$P/bin/bash"
    --host_platform=//build/kernel/kleaf/impl/platforms:host_termux
    --extra_toolchains=//build/kernel:termux_hermetic_toolchain,//termux_host:python_exec,//termux_host:python_runtime,//termux_host:ndk_android_arm64,//termux_host:ndk_android_arm
  )
fi

exec "$P/bin/bash" -e "$ROOT/tools/bazel" --batch \
  --output_user_root="$OUT_ROOT" \
  --server_javabase="$JAVA_HOME" \
  --host_jvm_args=-Xmx512m \
  --host_jvm_args=-XX:ActiveProcessorCount=2 \
  --host_jvm_args="-Djava.io.tmpdir=$TMPDIR" \
  "$cmd" "${args[@]}" "$@"
