#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Translator + Dictionary window (GTK3). Keyboard first, every control has an Arabic+English accessible name."""
import json, os, sys, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, Gdk, GLib, Gio
import td_core as C

MODES = [("translation", "الترجمة - Translation"), ("dictionary", "القاموس - Dictionary")]


def name(w, label, desc=None):
    a = w.get_accessible()
    a.set_name(label)
    if desc:
        a.set_description(desc)
    return w


def combo(items, label):
    c = Gtk.ComboBoxText()
    for _id, txt in items:
        c.append(_id, txt)
    c.set_active(0)
    name(c, label)
    return c


def labeled(box, text, widget):
    l = Gtk.Label(label=text, xalign=0)
    l.set_mnemonic_widget(widget)
    l.set_use_underline(False)
    box.pack_start(l, False, False, 0)
    box.pack_start(widget, False, False, 0)


def textview(label, editable):
    tv = Gtk.TextView()
    tv.set_editable(editable)
    tv.set_cursor_visible(True)           # keep a caret so Orca can read by line/word in the read-only box
    tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
    tv.set_accepts_tab(False)             # Tab moves to the next control instead of typing a tab
    name(tv, label)
    sw = Gtk.ScrolledWindow()
    sw.set_min_content_height(110)
    sw.set_shadow_type(Gtk.ShadowType.IN)
    sw.add(tv)
    return tv, sw


def get_text(tv):
    b = tv.get_buffer()
    return b.get_text(b.get_start_iter(), b.get_end_iter(), True)


class Win(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="مترجم خالد - Khaled Translator")
        self.set_default_size(640, 560)
        self.conf = C.load_conf()
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        outer.set_border_width(10)
        self.add(outer)

        self.mode = combo(MODES, "الوضع، Mode: الترجمة أو القاموس. استخدم الأسهم للتبديل")
        labeled(outer, "الوضع - Mode", self.mode)
        self.stack = Gtk.Stack()
        outer.pack_start(self.stack, True, True, 0)
        self.stack.add_named(self.build_translation(), "translation")
        self.stack.add_named(self.build_dictionary(), "dictionary")
        self.mode.connect("changed", self.on_mode)

        bar = Gtk.Box(spacing=6)
        self.keys_btn = name(Gtk.Button(label="مفاتيح المصادر - Provider keys"), "مفاتيح المصادر، Provider keys")
        self.keys_btn.connect("clicked", self.open_keys)
        self.close_btn = name(Gtk.Button(label="إغلاق - Close"), "إغلاق، Close")
        self.close_btn.connect("clicked", lambda *_: self.close())
        bar.pack_start(self.keys_btn, False, False, 0)
        bar.pack_end(self.close_btn, False, False, 0)
        outer.pack_start(bar, False, False, 0)

        self.status = Gtk.Label(label="", xalign=0)
        name(self.status, "الحالة، Status")
        outer.pack_start(self.status, False, False, 0)
        self.connect("key-press-event", self.on_key)
        self.last_result = ""
        self.last_lang = "ar"
        self.show_all()
        self.stack.set_visible_child_name("translation")
        self.mode.grab_focus()

    # --- translation pane. Tab order: provider, source, target, text, OK, result, speak, copy
    def build_translation(self):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        pitems = [("auto", "تلقائي، أول مصدر يشتغل - Auto")]
        for pid, label, ready in C.providers_status():
            pitems.append((pid, label if ready else label + " - مش جاهز"))
        self.t_prov = combo(pitems, "مصدر الترجمة، Translation provider")
        self.t_prov.set_active_id(self.conf.get("provider", "auto") if self.conf.get("provider") in [p[0] for p in pitems] else "auto")
        labeled(b, "مصدر الترجمة - Provider", self.t_prov)
        self.t_src = combo([("auto", "تلقائي - Auto detect")] + [(i, "%s (%s)" % (n, e)) for (i, n), e in zip(C.LANGS, ("Arabic", "English", "French"))], "من لغة، Source language")
        labeled(b, "من لغة - Source language", self.t_src)
        self.t_dst = combo([(i, "%s (%s)" % (n, e)) for (i, n), e in zip(C.LANGS, ("Arabic", "English", "French"))], "إلى لغة، Target language")
        labeled(b, "إلى لغة - Target language", self.t_dst)
        self.t_in, sw = textview("النص المراد ترجمته، Text to translate", True)
        labeled(b, "النص - Text", sw)
        self.t_ok = name(Gtk.Button(label="موافق، ترجم - OK"), "موافق، ترجم، OK translate")
        self.t_ok.connect("clicked", self.do_translate)
        b.pack_start(self.t_ok, False, False, 0)
        self.t_out, sw2 = textview("نتيجة الترجمة، Translation result", False)
        labeled(b, "النتيجة - Result", sw2)
        row = Gtk.Box(spacing=6)
        self.t_say = name(Gtk.Button(label="انطق النتيجة - Speak"), "انطق النتيجة، Speak result")
        self.t_say.connect("clicked", lambda *_: self.say_last())
        self.t_copy = name(Gtk.Button(label="انسخ النتيجة - Copy"), "انسخ النتيجة، Copy result")
        self.t_copy.connect("clicked", lambda *_: self.copy_last())
        row.pack_start(self.t_say, False, False, 0)
        row.pack_start(self.t_copy, False, False, 0)
        b.pack_start(row, False, False, 0)
        return b

    # --- dictionary pane
    def build_dictionary(self):
        b = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.d_w1 = name(Gtk.Entry(), "اكتب الكلمة الأولى، Type the first word")
        self.d_w1.connect("activate", self.do_lookup)
        labeled(b, "الكلمة الأولى - First word", self.d_w1)
        self.d_w2 = name(Gtk.Entry(), "الكلمة التانية، اختياري، Second word, optional")
        self.d_w2.connect("activate", self.do_lookup)
        labeled(b, "الكلمة التانية، اختياري - Second word, optional", self.d_w2)
        self.d_lang = combo([("auto", "تلقائي - Auto detect")] + [(i, "%s (%s)" % (n, e)) for (i, n), e in zip(C.LANGS, ("Arabic", "English", "French"))], "لغة الكلمة، Word language")
        labeled(b, "لغة الكلمة - Word language", self.d_lang)
        self.d_ok = name(Gtk.Button(label="ابحث - Search"), "ابحث، Search")
        self.d_ok.connect("clicked", self.do_lookup)
        b.pack_start(self.d_ok, False, False, 0)
        self.d_out, sw = textview("معنى الكلمة، Dictionary result", False)
        labeled(b, "النتيجة - Result", sw)
        row = Gtk.Box(spacing=6)
        s = name(Gtk.Button(label="انطق النتيجة - Speak"), "انطق النتيجة، Speak result")
        s.connect("clicked", lambda *_: self.say_last())
        c = name(Gtk.Button(label="انسخ النتيجة - Copy"), "انسخ النتيجة، Copy result")
        c.connect("clicked", lambda *_: self.copy_last())
        row.pack_start(s, False, False, 0)
        row.pack_start(c, False, False, 0)
        b.pack_start(row, False, False, 0)
        return b

    def on_mode(self, c):
        mid = c.get_active_id()
        self.stack.set_visible_child_name(mid)
        self.set_status("وضع الترجمة. Translation mode." if mid == "translation" else "وضع القاموس. Dictionary mode.")

    def set_status(self, t):
        self.status.set_text(t)

    def on_key(self, w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.close()
            return True
        return False

    # --- actions
    def busy(self, on):
        for w in (self.t_ok, self.d_ok):
            w.set_sensitive(not on)

    def do_translate(self, *_):
        text = get_text(self.t_in).strip()
        if not text:
            self.set_status("اكتب أو الصق النص الأول. Enter some text first.")
            C.speak("اكتب النص الأول", "ar")
            self.t_in.grab_focus()
            return
        prov, src, dst = self.t_prov.get_active_id(), self.t_src.get_active_id(), self.t_dst.get_active_id()
        self.conf["provider"] = prov
        C.save_conf(self.conf)
        self.busy(True)
        self.set_status("جاري الترجمة... Translating...")

        def work():
            try:
                res, pid, note = C.translate(text, src, dst, prov, self.conf)
                s = src if src != "auto" else C.detect_lang(text)
                C.save_last({"ok": True, "src": s, "dst": dst, "text": text, "result": res, "provider": pid, "note": note})
                GLib.idle_add(self.done_translate, res, dst, pid, note, None)
            except Exception as e:
                GLib.idle_add(self.done_translate, "", dst, "", "", e)
        threading.Thread(target=work, daemon=True).start()

    def done_translate(self, res, dst, pid, note, err):
        self.busy(False)
        if err:
            self.set_status("فشلت الترجمة. اتأكد من الإنترنت أو جرّب مصدر تاني. Translation failed.")
            C.speak("فشلت الترجمة. اتأكد من الإنترنت أو جرب مصدر تاني", "ar")
            return
        self.t_out.get_buffer().set_text(res)
        self.last_result, self.last_lang = res, dst
        used = C.PROV[pid][1].split(" (")[0] if pid in C.PROV else ""
        self.set_status(("اتترجمت بـ %s. %s" % (used, note)).strip() + " Done.")
        if self.conf.get("auto_speak", True):
            C.speak(res, dst)

    def do_lookup(self, *_):
        w1, w2 = self.d_w1.get_text().strip(), self.d_w2.get_text().strip()
        if not w1 and not w2:
            self.set_status("اكتب كلمة الأول. Type a word first.")
            C.speak("اكتب كلمة الأول", "ar")
            self.d_w1.grab_focus()
            return
        lang = self.d_lang.get_active_id()
        self.busy(True)
        self.set_status("جاري البحث... Searching...")

        def work():
            parts = []
            for w in (w1, w2):
                if w:
                    parts.append(C.lookup(w, lang, self.conf))
            GLib.idle_add(self.done_lookup, "\n\n=====\n\n".join(parts))
        threading.Thread(target=work, daemon=True).start()

    def done_lookup(self, text):
        self.busy(False)
        self.d_out.get_buffer().set_text(text)
        self.last_result = text
        self.last_lang = C.detect_lang(text.split("\n")[0])
        self.set_status("تم البحث. Done. اضغط Tab للوصول للنتيجة.")
        # speak only the headline so a long entry does not run on; the Speak button reads it all
        head = text.split("\n\n")[0]
        C.speak(head, "ar")

    def say_last(self):
        if not self.last_result:
            C.speak("مفيش نتيجة لسه", "ar")
            return
        C.speak(self.last_result, C.detect_lang(self.last_result) if self.stack.get_visible_child_name() == "dictionary" else self.last_lang)

    def copy_last(self):
        ok = bool(self.last_result) and C.set_clipboard(self.last_result)
        self.set_status("اتنسخت. Copied." if ok else "مفيش حاجة تتنسخ. Nothing to copy.")

    def open_keys(self, *_):
        d = Gtk.Dialog(title="مفاتيح المصادر - Provider keys", transient_for=self, modal=True)
        box = d.get_content_area()
        box.set_spacing(6)
        box.set_border_width(10)
        note = Gtk.Label(label="المفاتيح بتتحفظ في ملف خاص بيك بس على جهازك. الخانة الفاضية معناها ما يتغيرش حاجة. Empty means unchanged.", xalign=0)
        note.set_line_wrap(True)
        box.pack_start(note, False, False, 0)
        keys = C.load_keys()
        fields = {}
        spec = [("azure", "مفتاح مايكروسوفت Azure - Microsoft Translator key", True),
                ("azure_region", "منطقة Azure، مثلا global أو westeurope - Azure region", False),
                ("deepl", "مفتاح DeepL - DeepL key", True),
                ("gcloud", "مفتاح جوجل كلاود - Google Cloud key", True),
                ("libretranslate_url", "عنوان LibreTranslate - LibreTranslate URL", False),
                ("libretranslate", "مفتاح LibreTranslate لو موجود (key, optional)", True)]
        for k, label, secret in spec:
            e = Gtk.Entry()
            if secret:
                e.set_visibility(False)
                e.set_placeholder_text("محفوظ، اكتب جديد للتغيير" if keys.get(k) else "")
            else:
                e.set_text(self.conf.get(k, "") or "")
            name(e, label + (". محفوظ" if secret and keys.get(k) else ""))
            labeled(box, label, e)
            fields[k] = (e, secret)
        d.add_button("حفظ - Save", Gtk.ResponseType.OK)
        d.add_button("إلغاء - Cancel", Gtk.ResponseType.CANCEL)
        d.show_all()
        r = d.run()
        if r == Gtk.ResponseType.OK:
            for k, (e, secret) in fields.items():
                v = e.get_text().strip()
                if secret:
                    if v:
                        C.save_key(k, v)
                else:
                    self.conf[k] = v
            C.save_conf(self.conf)
            self.set_status("اتحفظ. افتح النافذة تاني عشان قايمة المصادر تتحدث. Saved.")
        d.destroy()


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.khaled.TranslatorDict", flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.win = None

    def do_activate(self):
        if self.win is None or not self.win.get_visible():
            self.win = Win(self)
        self.win.present()


def smoke():
    app = Gtk.Application(application_id="org.khaled.TranslatorDict.smoke")
    res = {}

    def act(a):
        w = Win(a)
        res["ok"] = True
        res["title"] = w.get_title()
        GLib.timeout_add(300, lambda: (w.destroy(), a.quit()))
    app.connect("activate", act)
    app.run([])
    print(json.dumps(res))


if __name__ == "__main__":
    if "--smoke" in sys.argv:
        smoke()
    else:
        sys.exit(App().run([sys.argv[0]]))
