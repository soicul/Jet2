import os
import sys
import shlex
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import build

TARGET = "x86_64-pc-freebsd12-elf"

SYSROOT = Path(os.environ["PS4_SYSROOT"])
OPENORBIS = Path(os.environ["OPENORBIS"])

# Separate PS4 build directory.
build.BUILD = ROOT / "build/ps4-core"
build.SHADOW = build.BUILD / "src"
build.OUT = build.BUILD / "wide"

build.BUILD.mkdir(parents=True, exist_ok=True)
build.OUT.mkdir(parents=True, exist_ok=True)

build.SYSROOTS[TARGET] = OPENORBIS

# Use the PS4 toolchain.
def ps4_compiler(target, name):
    path = shutil.which(name + "-21")
    if not path:
        raise RuntimeError(f"Missing compiler: {name}-21")
    return path

build.compiler = ps4_compiler

def ps4_target_flags(target):
    return [
        *shlex.split(os.environ["PS4_CXX_FLAGS"]),
        "-isystem", str(ROOT / "ps4/compat"),
        *shlex.split(os.environ["PS4_BASE_FLAGS"]),
        "-DJET2_PS4=1",
        "-DPS4",
        "-D__BSD_VISIBLE",
        "-D_BSD_SOURCE",
        "-idirafter", str(SYSROOT / "include"),
    ]

build.target_flags = ps4_target_flags

# Game-only wchar_t compatibility.
headers = SYSROOT / "include/c++/v1"
overlay = build.BUILD / "libcxx-game"

for name in [
    "__type_traits/is_integral.h",
    "__functional/hash.h",
]:
    source = headers / name
    text = source.read_text()

    text = text.replace(
        "#ifndef _LIBCPP_HAS_NO_WIDE_CHARACTERS",
        "#if 0"
    ).replace(
        "#if _LIBCPP_HAS_WIDE_CHARACTERS",
        "#if 0"
    )

    dest = overlay / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(text)

os.environ["GAME_CFLAGS"] = "-I" + str(overlay)

# Prepare the original game's sources.
print("=== Preparing PS4 source tree ===", flush=True)

build.sync_shadow()
build.virtual_aliases()

if "--all" not in sys.argv:

    # Compile one real game unit first.
    unit = (
        build.SHADOW /
        "JSRF/Actor/AimingWalkerAnimation.cpp"
    )

    config = json.loads(
        (build.JET2 / "config/project.json").read_text()
    )["compiler"]

    text = unit.read_text(encoding="latin-1")

    match = build.COMPILE_FLAGS.search(
        "\n".join(text.splitlines()[:20])
    )

    flags = build.x64_flags(
        (match.group(1) if match
         else config["flags_cpp"]).split()
    )

    flags += config["flags_game"].split()

    command = build.posix_command(
        TARGET, unit.suffix, flags
    )

    output = build.BUILD / "test.o"

    print(shlex.join(command), flush=True)

    subprocess.run(
        command + ["-o", str(output), str(unit)],
        cwd=unit.parent,
        check=True
    )

    print("PS4 CORE TEST: OK")

else:

    # Compile all game units without linking.
    (build.BUILD / "errors.txt").unlink(missing_ok=True)

    objects = build.compile_game(TARGET)

    manifest = build.BUILD / "objects.txt"
    manifest.write_text("\n".join(objects) + "\n")

    print(f"PS4 CORE: {len(objects)} objects")
    print(f"Manifest: {manifest}")
