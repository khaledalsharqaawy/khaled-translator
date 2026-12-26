#!/usr/bin/env bash
# Safe routing test: fake engines record commands and text; no audio is played.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CLI="$HERE/payload/td_cli.py"
T="$(mktemp -d)"
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/bin" "$T/home-auto/.local/bin" "$T/home-no-auto" "$T/runtime"
: > "$T/runtime/bus"
cat > "$T/fake-engine" <<'FAKE'
#!/usr/bin/env bash
name="${0##*/}"
{
  printf '%s|args=' "$name"
  printf '%s ' "$@"
  printf '|XDG=%s|DBUS=%s|text=' "${XDG_RUNTIME_DIR:-}" "${DBUS_SESSION_BUS_ADDRESS:-}"
  cat
  printf '\n'
} >> "$TTS_LOG"
if [ "$name" = auto-tts ] && [ "${FAKE_AUTO_FAIL:-0}" = 1 ]; then exit 7; fi
FAKE
chmod +x "$T/fake-engine"
ln -s "$T/fake-engine" "$T/bin/spd-say"
ln -s "$T/fake-engine" "$T/bin/espeak-ng"
ln -s "$T/fake-engine" "$T/home-auto/.local/bin/auto-tts"

# Auto TTS is deliberately absent from PATH, but present in ~/.local/bin.
export HOME="$T/home-auto" PATH="$T/bin:/usr/bin:/bin" TTS_LOG="$T/routes.log" XDG_RUNTIME_DIR="$T/runtime"
unset DBUS_SESSION_BUS_ADDRESS || true
python3 "$CLI" audio-status | tee "$T/status.txt"
grep -Fq 'auto-tts (' "$T/status.txt"
grep -Fq 'DBUS_SESSION_BUS_ADDRESS متاح' "$T/status.txt"
python3 "$CLI" speech-test | tee "$T/test.txt"
grep -Fq 'اختبارات المسارات المتاحة: 9، الفشل: 0' "$T/test.txt"
[ "$(grep -c '^auto-tts|' "$T/routes.log")" -eq 3 ]
[ "$(grep -c '^spd-say|' "$T/routes.log")" -eq 3 ]
[ "$(grep -c '^espeak-ng|' "$T/routes.log")" -eq 3 ]

# The shared-data install location is also discovered when not on PATH.
mkdir -p "$T/home-share/.local/share/auto-tts/bin"
ln -s "$T/fake-engine" "$T/home-share/.local/share/auto-tts/bin/auto-tts"
HOME="$T/home-share" python3 "$CLI" audio-status | tee "$T/share-status.txt"
grep -Fq "$T/home-share/.local/share/auto-tts/bin/auto-tts" "$T/share-status.txt"

# The ordinary PATH lookup remains a supported discovery route.
mkdir -p "$T/path-auto"
ln -s "$T/fake-engine" "$T/path-auto/auto-tts"
HOME="$T/home-path" PATH="$T/path-auto:$T/bin:/usr/bin:/bin" python3 "$CLI" audio-status | tee "$T/path-status.txt"
grep -Fq "$T/path-auto/auto-tts" "$T/path-status.txt"

# Text passed to Speech Dispatcher remains a single argument, not its SSIP pipe protocol.
python3 - "$HERE/payload" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import td_core as C
command, stdin_text = C._speech_command("spd-say", "/fake/spd-say", "!-!STOP", "ar", {}, True)
assert command[-2:] == ["--", "!-!STOP"], command
assert stdin_text is None, stdin_text
PY

# A failing Auto TTS invocation falls through to Speech Dispatcher.
if FAKE_AUTO_FAIL=1 python3 - "$HERE/payload" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import td_core as C
if not C.speak("مرحبا", "ar", wait=True):
    raise SystemExit(1)
PY
then
  grep -Fq 'spd-say|' "$T/routes.log"
else
  printf '%s\n' 'Fallback from Auto TTS to spd-say failed.' >&2
  exit 1
fi

# Without Auto TTS, Speech Dispatcher is the selected route.
export HOME="$T/home-no-auto" TTS_LOG="$T/fallback.log"
python3 "$CLI" audio-status | tee "$T/fallback-status.txt"
grep -Fq 'الصوت: spd-say (' "$T/fallback-status.txt"
printf '%s\n' 'Speech routing checks passed using fake backends. No real speech was played.'
