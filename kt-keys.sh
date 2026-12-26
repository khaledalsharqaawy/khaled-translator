#!/usr/bin/env bash
# Read-only inspection plus one idempotent write-back of GNOME's current key list.
set -u
BASE='org.gnome.settings-daemon.plugins.media-keys'
KEY='custom-keybindings'

printf '%s\n' '== Desktop session =='
echo "${XDG_CURRENT_DESKTOP:-} ${XDG_SESSION_TYPE:-}"

printf '\n%s\n' '== Current custom-keybindings value =='
printf '%s\n' '$ gsettings get org.gnome.settings-daemon.plugins.media-keys custom-keybindings'
gsettings get "$BASE" "$KEY" 2>&1
get_rc=$?
printf 'exit status: %s\n' "$get_rc"

if [ "$get_rc" -eq 0 ]; then
  current="$(gsettings get "$BASE" "$KEY" 2>&1)"
  read_rc=$?
  if [ "$read_rc" -eq 0 ]; then
    printf '\n%s\n' '== One write-back of the same value (does not add/remove shortcuts) =='
    printf '$ gsettings set org.gnome.settings-daemon.plugins.media-keys custom-keybindings "%s" 2>&1\n' "$current"
    gsettings set "$BASE" "$KEY" "$current" 2>&1
    printf 'exit status: %s\n' "$?"
  else
    printf 'Second read failed, exit status: %s\n' "$read_rc"
  fi
else
  printf '%s\n' 'Skipped the write-back because the initial read failed.'
fi

printf '\n%s\n' '== Installed schemas matching custom-keybinding =='
printf '%s\n' '$ gsettings list-schemas | grep custom-keybinding'
gsettings list-schemas 2>&1 | grep 'custom-keybinding'
list_rc=$?
printf 'grep exit status: %s\n' "$list_rc"
printf '%s\n' '$ gsettings list-relocatable-schemas | grep custom-keybinding'
gsettings list-relocatable-schemas 2>&1 | grep 'custom-keybinding'
list_rc=$?
printf 'grep exit status: %s\n' "$list_rc"

printf '\n%s\n' '== dconf dump (first 40 lines) =='
printf '%s\n' '$ dconf dump /org/gnome/settings-daemon/plugins/media-keys/ | head -40'
if command -v dconf >/dev/null 2>&1; then
  set -o pipefail
  dconf dump /org/gnome/settings-daemon/plugins/media-keys/ 2>&1 | head -40
  printf 'pipeline exit status: %s\n' "$?"
else
  printf '%s\n' 'dconf command is not installed.'
fi
