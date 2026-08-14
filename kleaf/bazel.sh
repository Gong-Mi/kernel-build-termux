#!/system/bin/sh
# Copyright (C) 2021 The Android Open Source Project
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#       http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

ROOT_DIR=$($(dirname $(dirname $(readlink -f "$0")))/gettop.sh)

if [ -z "$KLEAF_PYTHON3" ]; then
    if [ -x "$ROOT_DIR/prebuilts/build-tools/path/aarch64-termux/python3" ]; then
        PYTHON3="$ROOT_DIR/prebuilts/build-tools/path/aarch64-termux/python3"
    elif [ -x "$PREFIX/bin/python3" ]; then
        PYTHON3="$PREFIX/bin/python3"
    else
        PYTHON3="$ROOT_DIR/prebuilts/build-tools/path/linux-x86/python3"
    fi
else
    PYTHON3="$KLEAF_PYTHON3"
fi

exec "$PYTHON3" "$(dirname "$(readlink -f "$0")")/bazel.py" "$ROOT_DIR" "$@"
