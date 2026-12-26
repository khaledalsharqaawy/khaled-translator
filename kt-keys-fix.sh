#!/usr/bin/env bash
# Rebuild Khaled Translator's four GNOME shortcuts without replacing other entries.
set -u
BASE='org.gnome.settings-daemon.plugins.media-keys'
CUSTOM='org.gnome.settings-daemon.plugins.media-keys.custom-keybinding'
ROOT='/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings'
KT_HOME="${KT_HOME:-$HOME/.local/share/khaled-translator}"
PROGRAM="$KT_HOME/bin/khaled-translator"
ALT=0
if [ "${1:-}" = '--alt-keys' ]; then ALT=1
elif [ "$#" -gt 0 ]; then printf 'Usage: bash kt-keys-fix.sh [--alt-keys]\n' >&2; exit 2; fi

if ! command -v gsettings >/dev/null 2>&1; then
  printf '%s\n' 'ERROR: gsettings is not installed.' >&2
  exit 1
fi
if ! gsettings list-schemas 2>/dev/null | grep -qx "$BASE"; then
  printf 'ERROR: gsettings schema is unavailable: %s\n' "$BASE" >&2
  exit 1
fi
if ! gsettings list-relocatable-schemas 2>/dev/null | grep -qx "$CUSTOM"; then
  printf 'ERROR: relocatable schema is unavailable: %s\n' "$CUSTOM" >&2
  exit 1
fi
if [ ! -x "$PROGRAM" ]; then
  printf 'ERROR: translator executable not found: %s\n' "$PROGRAM" >&2
  printf '%s\n' 'Set KT_HOME if the installation uses a different location.' >&2
  exit 1
fi

# Merge our four paths into the existing GVariant string array. In particular,
# gsettings may print an empty array as "@as []", which is not Python syntax.
list_arg="$(python3 - "$BASE" "$ROOT" <<'PY'
import ast, subprocess, sys
schema, root = sys.argv[1:]
try:
    raw = subprocess.check_output(["gsettings", "get", schema, "custom-keybindings"], text=True, stderr=subprocess.STDOUT).strip()
    if raw.startswith("@as "):
        raw = raw[4:].strip()
    paths = ast.literal_eval(raw)
    if not isinstance(paths, list) or any(not isinstance(path, str) for path in paths):
        raise ValueError("custom-keybindings is not a string array")
except subprocess.CalledProcessError as exc:
    detail = exc.output.strip() if exc.output else str(exc)
    print("ERROR reading custom-keybindings: " + detail, file=sys.stderr)
    sys.exit(exc.returncode)
except Exception as exc:
    print("ERROR reading custom-keybindings: " + str(exc), file=sys.stderr)
    sys.exit(1)
own = [root + "/" + ident + "/" for ident in ("kt-window", "kt-clip", "kt-selection", "kt-last")]
for path in own:
    if path not in paths:
        paths.append(path)
print(repr(paths))
PY
)" || exit 1

printf '%s\n' '== Merge our paths into the existing GNOME custom-keybindings list =='
printf '%s\n' '$ gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings <merged-string-array> 2>&1'
list_output="$(gsettings set "$BASE" custom-keybindings "$list_arg" 2>&1)"
list_rc=$?
[ -z "$list_output" ] || printf '%s\n' "$list_output"
if [ "$list_rc" -ne 0 ]; then
  printf 'FAILED updating custom-keybindings, gsettings exit status %s\n' "$list_rc" >&2
  exit "$list_rc"
fi
list_after="$(gsettings get "$BASE" custom-keybindings 2>&1)"
list_read_rc=$?
if [ "$list_read_rc" -ne 0 ]; then
  printf 'FAILED reading custom-keybindings after write, gsettings exit status %s: %s\n' "$list_read_rc" "$list_after" >&2
  exit "$list_read_rc"
fi
for ident in kt-window kt-clip kt-selection kt-last; do
  path="$ROOT/$ident/"
  if ! printf '%s' "$list_after" | grep -Fq "'$path'"; then
    printf 'FAILED verification: gsettings custom-keybindings does not contain %s\n' "$path" >&2
    exit 1
  fi
done

gvariant_quote() {
  python3 -c 'import json,sys; print(json.dumps(sys.argv[1], ensure_ascii=False))' "$1"
}

set_and_verify() {
  local path="$1" key="$2" value="$3" expected output rc actual read_rc variant
  variant="$(gvariant_quote "$value")" || return 1
  printf '    set %s = %s\n' "$key" "$value"
  output="$(gsettings set "$path" "$key" "$variant" 2>&1)"
  rc=$?
  [ -z "$output" ] || printf '    gsettings output: %s\n' "$output"
  if [ "$rc" -ne 0 ]; then
    printf '    FAILED: gsettings set %s %s, exit status %s\n' "$path" "$key" "$rc" >&2
    return 1
  fi
  actual="$(gsettings get "$path" "$key" 2>&1)"
  read_rc=$?
  if [ "$read_rc" -ne 0 ]; then
    printf '    FAILED read-back: %s\n' "$actual" >&2
    return 1
  fi
  expected="'$value'"
  if [ "$actual" != "$expected" ]; then
    printf '    FAILED verification: expected %s, got %s\n' "$expected" "$actual" >&2
    return 1
  fi
}

if [ "$ALT" -eq 1 ]; then
  b1='<Super><Alt>1'; b2='<Super><Alt>2'; b3='<Super><Alt>3'; b4='<Super><Alt>4'
else
  b1='<Control><Alt>1'; b2='<Control><Alt>2'; b3='<Control><Alt>3'; b4='<Control><Alt>4'
fi

failed=0
while IFS='|' read -r ident label action binding; do
  path="$ROOT/$ident/"
  schema_path="$CUSTOM:$path"
  command="$PROGRAM $action"
  printf '\n%s\n' "$ident:"
  shortcut_ok=1
  for pair in "name|$label" "command|$command" "binding|$binding"; do
    key="${pair%%|*}"
    value="${pair#*|}"
    if ! set_and_verify "$schema_path" "$key" "$value"; then shortcut_ok=0; break; fi
  done
  if [ "$shortcut_ok" -eq 1 ]; then
    printf '  OK: %s is stored and reads back as %s\n' "$action" "'$binding'"
  else
    printf '  FAILED: %s was not fully stored; see the gsettings error/read-back above.\n' "$action"
    failed=1
  fi
done < <(printf '%s\n' \
  "kt-window|مترجم خالد: فتح النافذة|window|$b1" \
  "kt-clip|مترجم خالد: ترجمة الحافظة|clip|$b2" \
  "kt-selection|مترجم خالد: ترجمة النص المحدد|selection|$b3" \
  "kt-last|مترجم خالد: قراءة آخر ترجمة|last|$b4")

if [ "$failed" -ne 0 ]; then exit 1; fi
