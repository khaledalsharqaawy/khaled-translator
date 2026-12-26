#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import getpass, json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import td_core as C


def shortcut_status():
    base = "org.gnome.settings-daemon.plugins.media-keys"
    gnome_custom = base + ".custom-keybinding"
    mate_schema = "org.mate.control-center.keybinding"
    mate_root = "/org/mate/desktop/keybindings"
    gnome_root = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings"
    bindings = [
        ("kt-window", "window", "<Control><Alt>1", "<Super><Alt>1"),
        ("kt-clip", "clip", "<Control><Alt>2", "<Super><Alt>2"),
        ("kt-selection", "selection", "<Control><Alt>3", "<Super><Alt>3"),
        ("kt-last", "last", "<Control><Alt>4", "<Super><Alt>4"),
    ]

    def gsettings(*args):
        return subprocess.check_output(["gsettings", *args], text=True, stderr=subprocess.DEVNULL).strip()

    try:
        schemas = set(gsettings("list-schemas").splitlines())
        reloc = set(gsettings("list-relocatable-schemas").splitlines())
    except (OSError, subprocess.CalledProcessError):
        print("اختصارات النظام: gsettings غير متاح")
        return
    desktop = (os.environ.get("XDG_CURRENT_DESKTOP") or "").lower()
    if "mate" in desktop:
        session = "MATE"
    elif "gnome" in desktop:
        session = "GNOME"
    else:
        desktop = (os.environ.get("DESKTOP_SESSION") or "").lower()
        session = "MATE" if "mate" in desktop else "GNOME" if "gnome" in desktop else "غير معروف"
    have_mate = mate_schema in reloc or mate_schema in schemas
    have_gnome = base in schemas and gnome_custom in reloc
    if session == "MATE" and have_mate:
        selected = "MATE"
    elif session == "GNOME" and have_gnome:
        selected = "GNOME"
    elif have_mate:
        selected = "MATE"
    elif have_gnome:
        selected = "GNOME"
    else:
        selected = "غير متاح"
    print("جلسة الاختصارات: %s، الطريقة المختارة: %s" % (session, selected))
    exe = os.path.join(os.path.dirname(os.path.abspath(__file__)), "khaled-translator")
    for method, available in (("MATE", have_mate), ("GNOME", have_gnome)):
        if not available:
            continue
        for ident, command, _primary, _alt in bindings:
            if method == "MATE":
                path = mate_schema + ":" + mate_root + "/" + ident + "/"
                action_key = "action"
                action_expected = exe + " " + command
                try:
                    action = gsettings("get", path, action_key)
                    binding = gsettings("get", path, "binding")
                except (OSError, subprocess.CalledProcessError):
                    action, binding = "", ""
                listed = True
            else:
                key_path = gnome_root + "/" + ident + "/"
                path = gnome_custom + ":" + key_path
                action_key = "command"
                action_expected = exe + " " + command
                try:
                    current = gsettings("get", base, "custom-keybindings")
                    listed = ("'" + key_path + "'") in current
                    action = gsettings("get", path, action_key)
                    binding = gsettings("get", path, "binding")
                except (OSError, subprocess.CalledProcessError):
                    listed, action, binding = False, "", ""
            saved = listed and action == ("'" + action_expected + "'") and binding not in ("", "''", "'disabled'")
            state = "مسجل" if saved else "غير مسجل كما ينبغي"
            print("  %s %s: %s، binding=%s" % (method, command, state, binding or "غير متاح"))


def main(argv):
    cmd = argv[1] if len(argv) > 1 else "window"
    if cmd == "window":
        os.execv(sys.executable, [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "td_gui.py")])
    if cmd in ("clip", "clipboard"):
        d = C.quick("clipboard"); print(d.get("result") or d.get("error")); return 0 if d["ok"] else 1
    if cmd in ("selection", "sel"):
        d = C.quick("selection"); print(d.get("result") or d.get("error")); return 0 if d["ok"] else 1
    if cmd == "last":
        d = C.read_last(); print(d.get("result", "")); return 0 if d["ok"] else 1
    if cmd == "translate" and len(argv) >= 5:      # translate SRC DST text...   (no speech)
        res, pid, note = C.translate(" ".join(argv[4:]), argv[2], argv[3]); print(res, "[%s]" % pid); return 0
    if cmd == "define" and len(argv) >= 3:
        print(C.lookup(" ".join(argv[2:]))); return 0
    if cmd == "doctor":
        shortcut_status()
        print(C.speech_status())
        bad = 0
        for pid, ok, detail in C.diagnose():
            print("%-15s %s  %s" % (pid, {True: "شغال", False: "فاشل", None: "متخطى"}[ok], detail))
        words = C.lookup("hello")
        print("القاموس (hello):"); print(words)
        print("سجل الأخطاء: " + C.LOG_FILE)
        return 0
    if cmd == "audio-status":
        print(C.speech_status())
        return 0
    if cmd == "speech-test":
        return C.test_speech_paths()
    if cmd == "providers":
        for pid, label, ok in C.providers_status():
            print("%-15s %s %s" % (pid, "جاهز" if ok else "محتاج مفتاح/إعداد", label))
        return 0
    if cmd == "set-key" and len(argv) >= 3:
        k = argv[2]
        if k not in ("azure", "deepl", "gcloud", "libretranslate"):
            print("الأسماء: azure deepl gcloud libretranslate"); return 2
        v = getpass.getpass("اكتب المفتاح (مش هيظهر وانت بتكتب): ")
        C.save_key(k, v); print("اتحفظ في ملف خاص بيك بس."); return 0
    print("الأوامر: window | clip | selection | last | providers | doctor | audio-status | speech-test | set-key NAME | define WORD | translate SRC DST TEXT")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
