#!/bin/zsh
set -eu
if (( $# > 0 )); then
    exec /usr/bin/python3 "${0:A:h}/bridge.py" "$@"
fi
cd "${0:A:h}"
if ! /usr/bin/python3 -c 'import numpy; from PIL import Image; assert hasattr(Image, "Resampling")'; then
    echo '需要 NumPy 和 Pillow 9.1+，请查看 README。'
    exit 1
fi
if [[ ! -x ./Picker ]]; then
    /usr/bin/clang -fobjc-arc -framework Cocoa -Wno-deprecated-declarations Picker.m -o Picker
fi
exec ./Picker

