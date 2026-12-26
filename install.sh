#!/usr/bin/env bash
# مترجم خالد (Khaled Translator): ترجمة وقاموس عربي/إنجليزي/فرنسي، أونلاين، بصوت Auto TTS.
#   تثبيت:  bash install.sh          فحص:  bash install.sh --status          إزالة كاملة:  bash install.sh --uninstall
#   --alt-keys : استخدم Super+Alt+1..4 بدل Ctrl+Alt+1..4
# بيختار اختصارات MATE أو GNOME/Wayland حسب الجلسة، ومابيغيّرش إعدادات أوركا أو speech-dispatcher أو أي إعداد صوت.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
KT_HOME="${KT_HOME:-$HOME/.local/share/khaled-translator}"
CONF_DIR="${TD_CONF:-${XDG_CONFIG_HOME:-$HOME/.config}/khaled-translator}"
CACHE="${TD_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/khaled-translator}"
LINK="${KT_LINK:-$HOME/.local/bin/khaled-translator}"
DESKTOP="${XDG_DATA_HOME:-$HOME/.local/share}/applications/khaled-translator.desktop"
KB_DIR="/org/mate/desktop/keybindings"
KB_SCHEMA="org.mate.control-center.keybinding"
GNOME_SCHEMA="org.gnome.settings-daemon.plugins.media-keys"
GNOME_CUSTOM_SCHEMA="org.gnome.settings-daemon.plugins.media-keys.custom-keybinding"
GNOME_CUSTOM_ROOT="/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings"
# id|الاسم|الأمر|الاختصار المطلوب|البديل (بس لو المطلوب متعارض مع النظام)
KEYS="kt-window|مترجم خالد: فتح النافذة|window|<Control><Alt>1|<Super><Alt>1
kt-clip|مترجم خالد: ترجمة الحافظة|clip|<Control><Alt>2|<Super><Alt>2
kt-selection|مترجم خالد: ترجمة النص المحدد|selection|<Control><Alt>3|<Super><Alt>3
kt-last|مترجم خالد: قراءة آخر ترجمة|last|<Control><Alt>4|<Super><Alt>4"
APT_PKGS="python3-gi gir1.2-gtk-3.0 xclip espeak-ng pulseaudio-utils libglib2.0-bin"
say()  { printf '%s\n' "$*"; }
step() { printf '\n== %s\n' "$*"; }
FRESH=0; ALT=0; SKIP_APT=0; BAK=""

norm() { printf '%s' "$1" | tr 'A-Z' 'a-z' | sed 's/<primary>/<control>/g'; }
gvariant_quote() { python3 -c 'import json,sys; print(json.dumps(sys.argv[1], ensure_ascii=False))' "$1"; }
have_mate_kb() { command -v gsettings >/dev/null 2>&1 && { gsettings list-relocatable-schemas 2>/dev/null; gsettings list-schemas 2>/dev/null; } | grep -qx "$KB_SCHEMA"; }
have_gnome_kb() {
  command -v gsettings >/dev/null 2>&1 || return 1
  { gsettings list-schemas 2>/dev/null; } | grep -qx "$GNOME_SCHEMA" || return 1
  { gsettings list-relocatable-schemas 2>/dev/null; } | grep -qx "$GNOME_CUSTOM_SCHEMA"
}
current_desktop() {
  local d="$(printf '%s' "${XDG_CURRENT_DESKTOP:-}" | tr '[:upper:]' '[:lower:]')"
  case "$d" in *mate*) printf 'mate'; return ;; *gnome*) printf 'gnome'; return ;; esac
  d="$(printf '%s' "${DESKTOP_SESSION:-}" | tr '[:upper:]' '[:lower:]')"
  case "$d" in *mate*) printf 'mate' ;; *gnome*) printf 'gnome' ;; *) printf 'unknown' ;; esac
}
select_method() {
  local m="$(have_mate_kb && echo yes || echo no)" g="$(have_gnome_kb && echo yes || echo no)" d="$(current_desktop)"
  if [ "$d" = mate ] && [ "$m" = yes ]; then printf mate
  elif [ "$d" = gnome ] && [ "$g" = yes ]; then printf gnome
  elif [ "$m" = yes ]; then printf mate
  elif [ "$g" = yes ]; then printf gnome
  else printf none; fi
}
gnome_path() { printf '%s/%s/' "$GNOME_CUSTOM_ROOT" "$1"; }
gnome_update_paths() {
  # Safely merge/remove only our paths, preserving every other GNOME custom binding.
  python3 - "$1" "$GNOME_SCHEMA" "$GNOME_CUSTOM_ROOT" "$KEYS" <<'PY'
import ast, subprocess, sys
mode, schema, root, keys = sys.argv[1:]
try:
    raw = subprocess.check_output(["gsettings", "get", schema, "custom-keybindings"], text=True).strip()
    if raw.startswith("@as "):
        raw = raw[4:].strip()
    paths = ast.literal_eval(raw)
    if not isinstance(paths, list) or any(not isinstance(p, str) for p in paths):
        raise ValueError("custom-keybindings is not a string array")
except Exception as exc:
    print("تعذر قراءة قائمة اختصارات GNOME:", exc, file=sys.stderr)
    sys.exit(1)
own = [root + "/" + row.split("|", 1)[0] + "/" for row in keys.splitlines() if row]
if mode == "add":
    for path in own:
        if path not in paths:
            paths.append(path)
else:
    paths = [path for path in paths if path not in own]
result = subprocess.run(["gsettings", "set", schema, "custom-keybindings", repr(paths)])
sys.exit(result.returncode)
PY
}
mate_used_bindings() {
  { for s in org.mate.Marco.global-keybindings org.mate.Marco.window-keybindings org.mate.SettingsDaemon.plugins.media-keys; do
      gsettings list-recursively "$s" 2>/dev/null; done
    if command -v dconf >/dev/null 2>&1; then
      for d in $(dconf list "$KB_DIR/" 2>/dev/null | grep '/$' | grep -v '^kt-'); do
        gsettings get "$KB_SCHEMA:$KB_DIR/$d" binding 2>/dev/null
      done
    fi
  }
}
gnome_used_bindings() {
  gsettings list-recursively "$GNOME_SCHEMA" 2>/dev/null
  local raw path id
  raw="$(gsettings get "$GNOME_SCHEMA" custom-keybindings 2>/dev/null)" || return 0
  while IFS= read -r path; do
    [ -n "$path" ] || continue
    id="${path%/}"; id="${id##*/}"
    case "$id" in kt-window|kt-clip|kt-selection|kt-last) continue ;; esac
    gsettings get "$GNOME_CUSTOM_SCHEMA:$path" binding 2>/dev/null
  done < <(printf '%s\n' "$raw" | grep -oE "'/[^']*'")
}
used_bindings() { if [ "${ACTIVE_METHOD:-}" = gnome ]; then gnome_used_bindings; else mate_used_bindings; fi; }
mate_remove_keys() {
  have_mate_kb || return 0
  printf '%s\n' "$KEYS" | while IFS='|' read -r id _n _c _k _a; do gsettings reset-recursively "$KB_SCHEMA:$KB_DIR/$id/" >/dev/null 2>&1; done
  return 0
}
gnome_remove_keys() {
  have_gnome_kb || return 0
  gnome_update_paths remove || say "تنبيه: ما قدرتش أشيل مسارات مترجم خالد من قائمة GNOME."
  printf '%s\n' "$KEYS" | while IFS='|' read -r id _n _c _k _a; do gsettings reset-recursively "$GNOME_CUSTOM_SCHEMA:$(gnome_path "$id")" >/dev/null 2>&1; done
}
remove_keys() { mate_remove_keys; gnome_remove_keys; }
key_status() {
  local method id n cmd requested alt path p binding action stored expected_command
  for method in mate gnome; do
    if [ "$method" = mate ]; then have_mate_kb || continue; say "الطريقة: MATE gsettings"; fi
    if [ "$method" = gnome ]; then have_gnome_kb || continue; say "الطريقة: GNOME custom-keybindings عبر gsettings"; fi
    printf '%s\n' "$KEYS" | while IFS='|' read -r id n cmd requested alt; do
      if [ "$method" = mate ]; then p="$KB_SCHEMA:$KB_DIR/$id/"; path=""
      else p="$GNOME_CUSTOM_SCHEMA:$(gnome_path "$id")"; path="$(gnome_path "$id")"; fi
      binding="$(gsettings get "$p" binding 2>/dev/null)"
      if [ "$method" = mate ]; then action="$(gsettings get "$p" action 2>/dev/null)"
      else action="$(gsettings get "$p" command 2>/dev/null)"; fi
      expected_command="'$KT_HOME/bin/khaled-translator $cmd'"
      stored=no
      if [ "$method" = mate ]; then
        [ "$action" = "$expected_command" ] && [ "$binding" != "''" ] && [ "$binding" != "'disabled'" ] && stored=yes
      else
        gsettings get "$GNOME_SCHEMA" custom-keybindings 2>/dev/null | grep -Fq "'$path'" && [ "$action" = "$expected_command" ] && [ "$binding" != "''" ] && [ "$binding" != "'disabled'" ] && stored=yes
      fi
      if [ "$stored" = yes ]; then say "  $cmd: $binding (مسجل والقيمة محفوظة)"
      else say "  $cmd: غير مسجل كما ينبغي؛ binding=$binding command/action=$action"; fi
    done
  done
  [ "$(select_method)" != none ] || say "لا يوجد دعم اختصارات MATE أو GNOME في الجلسة الحالية."
}
remove_all() {
  pkill -u "$(id -u)" -f "td_gui.py" >/dev/null 2>&1
  remove_keys
  rm -f "$LINK" "$DESKTOP"; rmdir "$(dirname "$LINK")" >/dev/null 2>&1
  rm -rf "$KT_HOME" "$CONF_DIR" "$CACHE"
  [ -n "${1:-}" ] || say "تم حذف: البرنامج، الاختصارات الأربعة من MATE وGNOME، ملف قائمة البرامج، الإعدادات والمفاتيح اللي حفظتها، والملفات المؤقتة."
}
fail() {
  printf '\nخطأ: %s\n' "$*" >&2
  if [ "$FRESH" -eq 0 ] && [ -n "$BAK" ] && [ -d "$BAK" ]; then
    say "هرجّع النسخة اللي كانت شغالة..." >&2; rm -rf "$KT_HOME/bin" && mv "$BAK" "$KT_HOME/bin"
  fi
  if [ "$FRESH" -eq 1 ]; then say "هشيل اللي اتثبت في المحاولة دي..." >&2; remove_all quiet; fi
  printf 'أوركا وAuto TTS وأصواتك ما اتلمسوش. ابعت لي الرسالة اللي فوق.\n' >&2
  exit 1
}

do_status() {
  say "المجلد: $KT_HOME $( [ -x "$KT_HOME/bin/khaled-translator" ] && echo '(متثبت)' || echo '(مش متثبت)')"
  say "جلسة سطح المكتب: $(current_desktop)، الطريقة المختارة: $(select_method)"
  key_status
  if [ "${1:-}" = "--doctor" ] && [ -x "$KT_HOME/bin/khaled-translator" ]; then "$KT_HOME/bin/khaled-translator" doctor | head -40; fi
  [ -x "$KT_HOME/bin/khaled-translator" ] && "$KT_HOME/bin/khaled-translator" providers
  if [ -x "$KT_HOME/bin/khaled-translator" ]; then "$KT_HOME/bin/khaled-translator" audio-status; else say "الصوت: البرنامج مش متثبت بعد"; fi
  exit 0
}
for a in "$@"; do
  case "$a" in
    --uninstall) step "إزالة"; remove_all; step "خلصنا."; exit 0 ;;
    --status|--doctor) do_status "$a" ;;
    --alt-keys) ALT=1 ;;
    --no-apt) SKIP_APT=1 ;;
    *) say "أمر غير معروف: $a"; say "الأوامر: (بدون شيء) | --status | --doctor | --uninstall | --alt-keys | --no-apt"; exit 2 ;;
  esac
done
[ -n "${KT_SKIP_APT:-}" ] && SKIP_APT=1

[ "$(id -u)" -eq 0 ] && { say "ما تشغلش المثبّت بـ sudo. شغّله بحسابك العادي."; exit 1; }
command -v python3 >/dev/null 2>&1 || { say "python3 غير مثبت"; exit 1; }
for f in payload/td_core.py payload/td_gui.py payload/td_cli.py payload/khaled-translator; do [ -f "$HERE/$f" ] || { say "ملف ناقص: $f"; exit 1; }; done
[ -d "$KT_HOME" ] || FRESH=1

step "1. الحزم (apt)"
if [ "$SKIP_APT" -eq 0 ]; then
  MISSING=""; for p in $APT_PKGS; do dpkg -s "$p" >/dev/null 2>&1 || MISSING="$MISSING $p"; done
  if [ -n "$MISSING" ]; then
    say "محتاج أركّب:$MISSING"
    say "هيطلب كلمة سر المستخدم (sudo). وانت بتكتبها مش هتسمع حروف، ده طبيعي. دوس Enter في الآخر."
    sudo apt-get install -y $MISSING || fail "فشل تثبيت الحزم. تأكد من الإنترنت وأعد المحاولة."
  else say "كل الحزم موجودة."; fi
else say "تخطيت apt."; fi

step "2. تركيب البرنامج"
if [ "$FRESH" -eq 0 ] && [ -d "$KT_HOME/bin" ]; then BAK="$KT_HOME/bin.prev"; rm -rf "$BAK"; cp -a "$KT_HOME/bin" "$BAK"; fi
mkdir -p "$KT_HOME/bin" "$CONF_DIR" "$CACHE" || fail "ما قدرتش أعمل المجلدات"
cp "$HERE/payload/td_core.py" "$HERE/payload/td_gui.py" "$HERE/payload/td_cli.py" "$HERE/payload/khaled-translator" "$KT_HOME/bin/" || fail "فشل نسخ الملفات"
chmod +x "$KT_HOME/bin/khaled-translator" "$KT_HOME/bin/td_gui.py" "$KT_HOME/bin/td_cli.py"
cp "$HERE/install.sh" "$KT_HOME/uninstall.sh"
mkdir -p "$(dirname "$LINK")" && ln -sf "$KT_HOME/bin/khaled-translator" "$LINK"
mkdir -p "$(dirname "$DESKTOP")"
cat > "$DESKTOP" <<EOT
[Desktop Entry]
Type=Application
Name=Khaled Translator
Name[ar]=مترجم خالد
Comment=Translation and dictionary: Arabic, English, French
Comment[ar]=ترجمة وقاموس: عربي وإنجليزي وفرنسي
Exec=$KT_HOME/bin/khaled-translator window
Icon=accessories-dictionary
Categories=Utility;Accessibility;Dictionary;
Terminal=false
EOT

step "3. فحص ذاتي (بيترجم ويدوّر على كلمة فعلا من الإنترنت)"
export TD_CONF="$CONF_DIR" TD_CACHE="$CACHE"
OUT="$("$KT_HOME/bin/khaled-translator" translate en ar "Hello" 2>&1)"; RC=$?
if [ $RC -eq 0 ]; then say "الترجمة شغالة: Hello => $OUT"
else say "تنبيه: ما قدرتش أترجم دلوقتي ($OUT). ممكن الإنترنت أو المصادر المجانية واقفة مؤقتا. المثبّت كمل، جرّب بعدين من النافذة."; fi
"$KT_HOME/bin/khaled-translator" doctor 2>&1 | head -40
if [ -n "${DISPLAY:-}" ] || [ -n "${WAYLAND_DISPLAY:-}" ]; then
  timeout 30 /usr/bin/python3 "$KT_HOME/bin/td_gui.py" --smoke </dev/null 2>/dev/null | grep -q '"ok": true' && say "النافذة اتفتحت واتقفلت سليمة." || fail "النافذة ما فتحتش. شغّل: khaled-translator window وشوف الخطأ."
else say "(مفيش شاشة في الجلسة دي، فتخطيت فحص النافذة.)"; fi

step "4. الاختصارات"
KEY_REPORT=""
ACTIVE_METHOD="$(select_method)"
if [ "$ACTIVE_METHOD" = gnome ] || [ "$ACTIVE_METHOD" = mate ]; then
  say "جلسة $(current_desktop)، التسجيل عبر $ACTIVE_METHOD."
  if [ "$ACTIVE_METHOD" = gnome ]; then
    if ! gnome_update_paths add; then
      say "فشل إضافة مسارات الاختصارات لقائمة GNOME؛ ما سجّلتش اختصارات جديدة."
      ACTIVE_METHOD=none
    fi
  fi
  if [ "$ACTIVE_METHOD" != none ]; then
    USED="$(norm "$(used_bindings)")"
    while IFS='|' read -r id n c requested alt; do
      want="$requested"
      [ "$ALT" -eq 1 ] && want="$alt"
      why=""
      if printf '%s' "$USED" | grep -qF "'$(norm "$want")'"; then
        if [ "$ALT" -eq 0 ] && [ "$want" != "$alt" ] && ! printf '%s' "$USED" | grep -qF "'$(norm "$alt")'"; then
          why="الاختصار المطلوب مستخدم"; want="$alt"
        else
          KEY_REPORT="$KEY_REPORT\n  $c: فشل التسجيل، الاختصار $want مستخدم بالفعل"; continue
        fi
      fi
      if [ "$ACTIVE_METHOD" = mate ]; then
        P="$KB_SCHEMA:$KB_DIR/$id/"
        gsettings set "$P" name "$(gvariant_quote "$n")" && gsettings set "$P" action "$(gvariant_quote "$KT_HOME/bin/khaled-translator $c")" && gsettings set "$P" binding "$(gvariant_quote "$want")" || { KEY_REPORT="$KEY_REPORT\n  $c: فشل التسجيل"; continue; }
      else
        P="$GNOME_CUSTOM_SCHEMA:$(gnome_path "$id")"
        gsettings set "$P" name "$(gvariant_quote "$n")" && gsettings set "$P" command "$(gvariant_quote "$KT_HOME/bin/khaled-translator $c")" && gsettings set "$P" binding "$(gvariant_quote "$want")" || { KEY_REPORT="$KEY_REPORT\n  $c: فشل التسجيل"; continue; }
      fi
      saved="$(gsettings get "$P" binding 2>/dev/null)"
      if [ "$saved" = "'$want'" ]; then
        if [ -n "$why" ]; then KEY_REPORT="$KEY_REPORT\n  تنبيه: $why، فاستخدمت البديل $want ($c)"; else KEY_REPORT="$KEY_REPORT\n  $c: $want (اتأكدت من القيمة المخزنة)"; fi
      else KEY_REPORT="$KEY_REPORT\n  $c: فشل التحقق من القيمة المخزنة"; fi
    done <<< "$KEYS"
    printf '%b\n' "$KEY_REPORT"
    if [ "$ACTIVE_METHOD" = gnome ] && [ -n "${WAYLAND_DISPLAY:-}" ]; then
      say "سجّلت القيم وقرأت الاختصارات من gsettings؛ الاختبار الفعلي يعتمد على جلسة GNOME بعد تسجيل الخروج والدخول."
    elif command -v xdotool >/dev/null 2>&1 && [ -n "${DISPLAY:-}" ]; then
      say "القيم اتسجلت واتقرت تاني من gsettings. جرّب الاختصارات في جلستك للتأكد من استجابتها."
    else say "القيم اتسجلت واتقرت تاني من gsettings. جرّب الاختصارات في جلستك."; fi
  fi
else
  say "مافيش دعم MATE أو GNOME custom keybindings متاح. الأوامر: khaled-translator window | clip | selection | last"
fi

[ -n "$BAK" ] && rm -rf "$BAK"
# مفيش أي عملية تفضل شغالة من المثبّت: أي ابن لسه عايش بنقفله، وبنطبع كل اللي لسه على التيرمنال ده عشان نعرف
pkill -P $$ -x -f "xdotool|xclip|espeak-ng|auto-tts|td_gui|khaled-translator" >/dev/null 2>&1
TT="$(ps -o tty= -p $$ 2>/dev/null | tr -d ' ')"
if [ -n "$TT" ] && [ "$TT" != "?" ]; then
  OTHERS="$(ps -t "$TT" -o pid=,ppid=,stat=,comm=,args= 2>/dev/null | awk -v me=$$ -v par=$PPID '$1!=me && $1!=par && $4!="ps" && $4!="awk" && $4!="sh" && $4!="grep" && $4!="pgrep" && $4!="sleep" {print}' | grep -v -E ' (bash|-bash)( |$)' )"
  if [ -n "$OTHERS" ]; then
    mkdir -p "$CACHE"; printf '%s\n' "$OTHERS" > "$CACHE/installer-leftover.txt"
    say "تنبيه: لسه فيه عمليات على التيرمنال ده (دي اللي بتخلي رسالة الإغلاق تظهر). ابعتلي السطور دي:"
    printf '%s\n' "$OTHERS"
  else
    say "تأكدت: مفيش أي عملية من المثبّت لسه شغالة على التيرمنال. لو رسالة الإغلاق لسه بتظهر فهي من حاجة تانية فتحتها في نفس التيرمنال."
  fi
fi
step "تم التثبيت: مترجم خالد"
say "اختصارات مترجم خالد: window / clip / selection / last (راجع قيم التسجيل أعلاه)."
if [ "$ALT" -eq 1 ]; then say "المطلوب كان Super+Alt+1..4 (--alt-keys)."; else say "المطلوب كان Ctrl+Alt+1..4، والبديل Super+Alt يُستخدم عند التعارض."; fi
say "تنبيه: الاختصارات دي عامة في النظام. لو برنامج عنده نفس الاختصار (زي Ctrl+Alt+1..4 لعناوين Writer في LibreOffice) هتشتغل بتاعتنا بدله."
say "مفاتيح مايكروسوفت Azure وDeepL وغيرها: من زرار مفاتيح المصادر في النافذة، أو khaled-translator set-key azure (بتكتبها مش هتظهر)."
say "فحص: bash install.sh --status      اختبار النطق: khaled-translator speech-test      إزالة كاملة: bash install.sh --uninstall"
exit 0
