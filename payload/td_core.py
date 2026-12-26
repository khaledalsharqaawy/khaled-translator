#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Translator + Dictionary core (stdlib only). Languages: ar, en, fr."""
import json, os, re, shutil, subprocess, sys, time, html, urllib.parse, urllib.request, urllib.error

LANGS = [("ar", "عربي"), ("en", "إنجليزي"), ("fr", "فرنسي")]
LANG_NAME = dict(LANGS)
UA = "TranslatorDict/1.0 (personal accessibility tool)"
CONF_DIR = os.environ.get("TD_CONF") or os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "khaled-translator")
CACHE_DIR = os.environ.get("TD_CACHE") or os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "khaled-translator")
CONF_FILE = os.path.join(CONF_DIR, "config.json")
KEYS_FILE = os.path.join(CONF_DIR, "keys.json")
LAST_FILE = os.path.join(CACHE_DIR, "last.json")
LOG_FILE = os.path.join(CACHE_DIR, "td.log")

AR_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
TASHKEEL = re.compile(r"[\u064B-\u065F\u0670\u0640]")
FR_ACC = re.compile(r"[àâçéèêëîïôûùüÿœæÀÂÇÉÈÊËÎÏÔÛÙÜŸŒÆ]")
FR_WORDS = set("le la les un une des du de et est sont je tu il elle nous vous ils elles pas que qui dans pour avec sur ce cette mon ma mes ton ta son sa ses au aux ne se en y où comme mais ou donc bonjour merci oui non très plus être avoir fait faire".split())
EN_WORDS = set("the a an and is are was were i you he she we they it not that this with for on in of to be have has do does at by from as but or my your his her our their what which who hello thank yes no very more".split())


def log(*a):
    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(time.strftime("%F %T ") + " ".join(str(x) for x in a) + "\n")
        if os.path.getsize(LOG_FILE) > 200000:
            os.replace(LOG_FILE, LOG_FILE + ".1")
    except Exception:
        pass


# ------------------------------------------------------------------ config / keys
DEFAULT_CONF = {"provider": "auto", "quick_arabic_target": "en", "auto_speak": True,
                "azure_region": "global", "libretranslate_url": "", "speak_rate_fr": 160}


def load_conf():
    c = dict(DEFAULT_CONF)
    try:
        with open(CONF_FILE, encoding="utf-8") as f:
            c.update(json.load(f))
    except Exception:
        pass
    return c


def save_conf(c):
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = CONF_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
    os.replace(tmp, CONF_FILE)


def load_keys():
    try:
        with open(KEYS_FILE, encoding="utf-8") as f:
            d = json.load(f)
            return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def save_key(name, value):
    """Keys are stored in a private file (mode 0600). Never printed, never logged."""
    os.makedirs(CONF_DIR, exist_ok=True)
    try:
        os.chmod(CONF_DIR, 0o700)
    except Exception:
        pass
    d = load_keys()
    if value:
        d[name] = value.strip()
    else:
        d.pop(name, None)
    tmp = KEYS_FILE + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(d, f)
    os.chmod(tmp, 0o600)
    os.replace(tmp, KEYS_FILE)


# ------------------------------------------------------------------ language detection
def detect_lang(text):
    ar = len(AR_RE.findall(text))
    lat = len(re.findall(r"[A-Za-zÀ-ÿŒœ]", text))
    if ar and ar >= lat:
        return "ar"
    if not lat:
        return "en"
    if FR_ACC.search(text):
        # accents also occur in loan words, so require no strong English signal
        words = re.findall(r"[a-zà-ÿœ']+", text.lower())
        if sum(w in EN_WORDS for w in words) > sum(w in FR_WORDS for w in words) + 1:
            return "en"
        return "fr"
    words = re.findall(r"[a-z']+", text.lower())
    fr = sum(w in FR_WORDS for w in words)
    en = sum(w in EN_WORDS for w in words)
    return "fr" if fr > en else "en"


# ------------------------------------------------------------------ http
class ProviderError(Exception):
    pass


def http(url, data=None, headers=None, timeout=12, method=None):
    h = {"User-Agent": UA}
    h.update(headers or {})
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data).encode()
        h.setdefault("Content-Type", "application/x-www-form-urlencoded")
    elif isinstance(data, str):
        data = data.encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        raise ProviderError("HTTP %s" % e.code)
    except Exception as e:
        raise ProviderError(type(e).__name__)


def chunks(text, limit):
    text = text.strip()
    if len(text) <= limit:
        return [text]
    parts, cur = [], ""
    for s in re.split(r"(?<=[.!?؟۔\n])\s*", text):
        if not s:
            continue
        while len(s) > limit:
            cut = s.rfind(" ", 0, limit)
            cut = cut if cut > 0 else limit
            if cur:
                parts.append(cur); cur = ""
            parts.append(s[:cut]); s = s[cut:].lstrip()
        if len(cur) + len(s) + 1 > limit and cur:
            parts.append(cur); cur = s
        else:
            cur = (cur + " " + s).strip()
    if cur:
        parts.append(cur)
    return parts


# ------------------------------------------------------------------ providers
def p_google(t, s, d, keys, conf):
    errs = []
    try:
        q = urllib.parse.urlencode({"client": "gtx", "sl": s or "auto", "tl": d, "dt": "t", "q": t})
        out = json.loads(http("https://translate.googleapis.com/translate_a/single?" + q))
        r = "".join(seg[0] for seg in out[0] if seg and seg[0])
        if r:
            return r
    except Exception as e:
        errs.append("gtx:%s" % e)
    try:     # second keyless Google endpoint (different quota)
        q = urllib.parse.urlencode({"client": "dict-chrome-ex", "sl": s or "auto", "tl": d, "q": t})
        out = json.loads(http("https://clients5.google.com/translate_a/t?" + q))
        r = " ".join((x[0] if isinstance(x, list) else x) for x in out if x)
        if r.strip():
            return r
    except Exception as e:
        errs.append("dict-chrome:%s" % e)
    raise ProviderError(" ".join(errs) or "empty")


def _mm_ok(r, src_text):
    r = (r or "").strip()
    if not r or r.startswith("[") or "ترجمة المصطلح" in r or re.search("[\uFB50-\uFDFF\uFE70-\uFEFF]", r):
        return False          # placeholders and reversed presentation-form garbage that MyMemory sometimes returns
    return "MYMEMORY WARNING" not in r.upper() and "INVALID" not in r.upper()[:30]


def p_mymemory(t, s, d, keys, conf):
    s = s if s in ("ar", "en", "fr") else detect_lang(t)
    out = json.loads(http("https://api.mymemory.translated.net/get?" + urllib.parse.urlencode({"q": t, "langpair": "%s|%s" % (s, d)})))
    if out.get("responseStatus") not in (200, "200"):
        raise ProviderError("mymemory-limit")
    cands = [(out.get("responseData") or {}).get("translatedText")]
    cands += [m.get("translation") for m in sorted(out.get("matches") or [], key=lambda m: -int(m.get("quality") or 0)) if isinstance(m, dict)]
    for c in cands:
        if _mm_ok(c, t):
            return html.unescape(c)
    raise ProviderError("mymemory-bad")


LINGVA = ["https://lingva.ml", "https://lingva.thedaviddelta.com", "https://lingva.lunar.icu"]


def p_lingva(t, s, d, keys, conf):
    last = None
    for base in LINGVA:
        try:
            out = json.loads(http("%s/api/v1/%s/%s/%s" % (base, s or "auto", d, urllib.parse.quote(t, safe="")), timeout=8))
            if out.get("translation"):
                return out["translation"]
        except Exception as e:
            last = e
    raise ProviderError("lingva-down")


def p_azure(t, s, d, keys, conf):
    k = keys.get("azure")
    if not k:
        raise ProviderError("no-key")
    q = {"api-version": "3.0", "to": d}
    if s:
        q["from"] = s
    hd = {"Ocp-Apim-Subscription-Key": k, "Content-Type": "application/json; charset=UTF-8",
          "Ocp-Apim-Subscription-Region": conf.get("azure_region") or "global"}
    out = json.loads(http("https://api.cognitive.microsofttranslator.com/translate?" + urllib.parse.urlencode(q), json.dumps([{"Text": t}]), hd))
    return out[0]["translations"][0]["text"]


def p_deepl(t, s, d, keys, conf):
    k = keys.get("deepl")
    if not k:
        raise ProviderError("no-key")
    host = "api-free.deepl.com" if k.endswith(":fx") else "api.deepl.com"
    tg = {"en": "EN-US", "ar": "AR", "fr": "FR"}[d]
    data = {"text": t, "target_lang": tg}
    if s:
        data["source_lang"] = s.upper()
    out = json.loads(http("https://%s/v2/translate" % host, data, {"Authorization": "DeepL-Auth-Key " + k}))
    return out["translations"][0]["text"]


def p_gcloud(t, s, d, keys, conf):
    k = keys.get("gcloud")
    if not k:
        raise ProviderError("no-key")
    data = {"q": t, "target": d, "format": "text"}
    if s:
        data["source"] = s
    out = json.loads(http("https://translation.googleapis.com/language/translate/v2?key=" + urllib.parse.quote(k), data))
    return html.unescape(out["data"]["translations"][0]["translatedText"])


def p_libre(t, s, d, keys, conf):
    base = (conf.get("libretranslate_url") or "").rstrip("/")
    if not base:
        raise ProviderError("no-url")
    data = {"q": t, "source": s or "auto", "target": d, "format": "text"}
    if keys.get("libretranslate"):
        data["api_key"] = keys["libretranslate"]
    return json.loads(http(base + "/translate", data))["translatedText"]


# id, Arabic label, function, needs key, max chunk
PROVIDERS = [
    ("google", "جوجل (بدون مفتاح، غير رسمي)", p_google, None, 1500),
    ("mymemory", "MyMemory (بدون مفتاح، حد يومي)", p_mymemory, None, 450),
    ("lingva", "Lingva (بدون مفتاح، واجهة جوجل)", p_lingva, None, 1200),
    ("azure", "مايكروسوفت Azure (يحتاج مفتاح)", p_azure, "azure", 4000),
    ("deepl", "DeepL (يحتاج مفتاح)", p_deepl, "deepl", 4000),
    ("gcloud", "جوجل كلاود الرسمي (يحتاج مفتاح)", p_gcloud, "gcloud", 4000),
    ("libretranslate", "LibreTranslate (عنوان خاص)", p_libre, "url", 3000),
]
PROV = {p[0]: p for p in PROVIDERS}
AUTO_ORDER = ["azure", "deepl", "gcloud", "google", "mymemory", "lingva", "libretranslate"]


def provider_ready(pid, keys, conf):
    need = PROV[pid][3]
    if need == "url":
        return bool(conf.get("libretranslate_url"))
    return need is None or bool(keys.get(need))


def translate(text, src, dst, provider="auto", conf=None, keys=None):
    """Returns (result, provider_id_used, note). Raises ProviderError if all fail."""
    conf = conf or load_conf()
    keys = keys if keys is not None else load_keys()
    text = (text or "").strip()
    if not text:
        raise ProviderError("empty-input")
    if src in (None, "", "auto"):
        src = detect_lang(text)
    if src == dst:
        return text, "none", "same-language"
    order = []
    if provider != "auto" and provider in PROV:
        order.append(provider)
    order += [p for p in AUTO_ORDER if p not in order]
    errs, note = [], ""
    for pid in order:
        if not provider_ready(pid, keys, conf):
            if pid == provider:
                note = "المصدر %s محتاج مفتاح أو إعداد" % PROV[pid][1].split(" (")[0]
            continue
        fn, limit = PROV[pid][2], PROV[pid][4]
        try:
            outp = []
            for part in chunks(text, limit):
                outp.append(fn(part, src if pid != "google" else src, dst, keys, conf))
            res = re.sub("[\u200e\u200f\u202a-\u202e]", "", " ".join(outp)).strip()
            if res:
                if provider != "auto" and pid != provider and not note:
                    note = "المصدر %s ما اشتغلش، اتترجمت بـ %s" % (PROV[provider][1].split(" (")[0], PROV[pid][1].split(" (")[0])
                return res, pid, note
        except Exception as e:
            errs.append("%s:%s" % (pid, e))
            log("provider failed", pid, e)
    raise ProviderError("; ".join(errs) or "no-provider")


# ------------------------------------------------------------------ last result
def save_last(d):
    os.makedirs(CACHE_DIR, exist_ok=True)
    d = dict(d, time=time.time())
    with open(LAST_FILE, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False)


def load_last():
    try:
        with open(LAST_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


# ------------------------------------------------------------------ speech
def _absolute_executable(path):
    if not path:
        return None
    path = os.path.abspath(os.path.expanduser(path))
    if os.path.isfile(path) and os.access(path, os.X_OK):
        return path
    return None


def _auto_tts_path():
    home = os.path.expanduser("~")
    data_home = os.environ.get("XDG_DATA_HOME") or os.path.join(home, ".local", "share")
    share_roots = [os.path.join(home, ".local", "share", "auto-tts"), os.path.join(data_home, "auto-tts")]
    candidates = [
        os.path.join(home, ".local", "bin", "auto-tts"),
        "/usr/local/bin/auto-tts",
        shutil.which("auto-tts"),
    ]
    for root in share_roots:
        candidates.extend([
            root,
            os.path.join(root, "auto-tts"),
            os.path.join(root, "bin", "auto-tts"),
            os.path.join(root, "venv", "bin", "auto-tts"),
            os.path.join(root, ".venv", "bin", "auto-tts"),
            os.path.join(root, "node_modules", ".bin", "auto-tts"),
        ])
    seen = set()
    for candidate in candidates:
        exe = _absolute_executable(candidate)
        if exe and exe not in seen:
            return exe
        if candidate:
            seen.add(candidate)
    return None


def _which(name):
    if name == "auto-tts":
        return _auto_tts_path()
    home = os.path.expanduser("~")
    candidates = [
        os.path.join(home, ".local", "bin", name),
        "/usr/local/bin/" + name,
        shutil.which(name),
        "/usr/bin/" + name,
        "/bin/" + name,
    ]
    seen = set()
    for candidate in candidates:
        exe = _absolute_executable(candidate)
        if exe and exe not in seen:
            return exe
        if candidate:
            seen.add(candidate)
    return None


def speech_paths():
    return {name: _which(name) for name in ("auto-tts", "spd-say", "espeak-ng")}


def speech_environment():
    env = os.environ.copy()
    runtime = env.get("XDG_RUNTIME_DIR")
    if not runtime:
        candidate = "/run/user/%s" % os.getuid()
        if os.path.isdir(candidate):
            runtime = candidate
            env["XDG_RUNTIME_DIR"] = candidate
    if not env.get("DBUS_SESSION_BUS_ADDRESS") and runtime:
        bus = os.path.join(runtime, "bus")
        if os.path.exists(bus):
            env["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=" + bus
    return env


def speech_status():
    paths = speech_paths()
    available = [(name, paths[name]) for name in ("auto-tts", "spd-say", "espeak-ng") if paths[name]]
    if not available:
        message = "الصوت: مفيش محرك متاح (auto-tts / spd-say / espeak-ng)"
    else:
        labels = ["%s (%s)" % (name, path) for name, path in available]
        message = "الصوت: " + labels[0]
        if len(labels) > 1:
            message += "؛ البدائل بالترتيب: " + " ثم ".join(labels[1:])
    env = speech_environment()
    message += "; XDG_RUNTIME_DIR %s؛ DBUS_SESSION_BUS_ADDRESS %s" % (
        "متاح" if env.get("XDG_RUNTIME_DIR") else "مش متاح",
        "متاح" if env.get("DBUS_SESSION_BUS_ADDRESS") else "مش متاح",
    )
    return message


def _speech_command(engine, exe, text, lang, conf, wait):
    if engine == "auto-tts":
        return [exe, "speak"], text
    if engine == "spd-say":
        cmd = [exe, "--language", lang]
        if wait:
            cmd.append("--wait")
        cmd.extend(["--", text])
        return cmd, None
    if engine == "espeak-ng":
        cmd = [exe, "-v", lang]
        if lang == "fr":
            cmd.extend(["-s", str(conf.get("speak_rate_fr", 160))])
        cmd.append("--stdin")
        return cmd, text
    raise ValueError("unknown speech engine: " + str(engine))


def _speak_once(text, lang, engine, exe, wait=False):
    conf = load_conf()
    cmd, input_text = _speech_command(engine, exe, text, lang, conf, wait)
    env = speech_environment()
    try:
        if wait:
            run_args = {
                "text": True, "encoding": "utf-8", "capture_output": True,
                "timeout": 180, "env": env,
            }
            if input_text is None:
                run_args["stdin"] = subprocess.DEVNULL
            else:
                run_args["input"] = input_text
            result = subprocess.run(cmd, **run_args)
            if result.returncode == 0:
                return True, ""
            detail = (result.stderr or result.stdout or "exit status %s" % result.returncode).strip()
            return False, detail
        proc = subprocess.Popen(
            cmd, stdin=subprocess.PIPE if input_text is not None else subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True, env=env, text=True, encoding="utf-8",
        )
        if input_text is not None:
            proc.stdin.write(input_text)
            proc.stdin.close()
        return True, ""
    except Exception as exc:
        return False, str(exc)


def speak(text, lang=None, wait=False, engine=None):
    """Speak with Auto TTS first, then Speech Dispatcher, then espeak-ng.
    Set wait=True to wait for playback completion and verify the command's result."""
    text = (text or "").strip()
    if not text:
        return False
    lang = lang if lang in ("ar", "en", "fr") else detect_lang(text)
    paths = speech_paths()
    order = [engine] if engine else ["auto-tts", "spd-say", "espeak-ng"]
    for candidate in order:
        exe = paths.get(candidate)
        if not exe:
            continue
        ok, detail = _speak_once(text, lang, candidate, exe, wait=wait)
        if ok:
            return True
        log("speech backend failed", candidate, detail)
        if engine:
            return False
    return False


def test_speech_paths():
    samples = {
        "ar": "ده اختبار قصير للصوت العربي.",
        "en": "This is a short English speech test.",
        "fr": "Ceci est un court test de parole en français.",
    }
    paths = speech_paths()
    tested = 0
    failed = 0
    for engine in ("auto-tts", "spd-say", "espeak-ng"):
        exe = paths.get(engine)
        if not exe:
            print("%-10s غير موجود، تخطيت اختباره" % engine)
            continue
        for lang, text in samples.items():
            tested += 1
            ok, detail = _speak_once(text, lang, engine, exe, wait=True)
            if ok:
                print("%-10s %-2s شغال، أمر النطق اكتمل" % (engine, lang))
            else:
                failed += 1
                print("%-10s %-2s فشل: %s" % (engine, lang, detail or "سبب غير متاح"))
    if not tested:
        print("مفيش محرك صوت متاح للاختبار.")
        return 1
    print("اختبارات المسارات المتاحة: %d، الفشل: %d. الاختبار هنا يثبت نجاح أمر النطق، مش جودة الصوت." % (tested, failed))
    return 1 if failed else 0


# ------------------------------------------------------------------ clipboard / selection
def _run(cmd, timeout=3):
    try:
        r = subprocess.run(cmd, capture_output=True, timeout=timeout)
        if r.returncode == 0:
            return r.stdout.decode("utf-8", "replace")
    except Exception:
        pass
    return ""


def get_clipboard():
    if shutil.which("xclip"):
        t = _run(["xclip", "-o", "-selection", "clipboard"])
        if t.strip():
            return t
    if shutil.which("xsel"):
        return _run(["xsel", "-b", "-o"])
    return ""


def get_selection():
    if shutil.which("xclip"):
        t = _run(["xclip", "-o", "-selection", "primary"])
        if t.strip():
            return t
    if shutil.which("xsel"):
        return _run(["xsel", "-p", "-o"])
    return ""


def set_clipboard(text):
    try:
        if shutil.which("xclip"):
            p = subprocess.Popen(["xclip", "-selection", "clipboard"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            p.stdin.write(text.encode("utf-8")); p.stdin.close()
            return True
    except Exception:
        pass
    return False


# ------------------------------------------------------------------ quick translate (Ctrl+2 clipboard, Ctrl+3 selection)
def quick_target(src, conf):
    if src == "ar":
        return conf.get("quick_arabic_target", "en") if conf.get("quick_arabic_target") in ("en", "fr") else "en"
    return "ar"


def quick(source_kind, do_speak=True):
    """source_kind: 'clipboard' or 'selection'. Returns dict."""
    conf = load_conf()
    text = get_clipboard() if source_kind == "clipboard" else get_selection()
    text = (text or "").strip()
    if len(text) > 6000:
        text = text[:6000]
    if not text:
        msg = "مفيش نص في الحافظة" if source_kind == "clipboard" else "مفيش نص محدد. حدد النص الأول"
        if do_speak:
            speak(msg, "ar")
        return {"ok": False, "error": msg}
    src = detect_lang(text)
    dst = quick_target(src, conf)
    try:
        res, pid, note = translate(text, src, dst, conf.get("provider", "auto"), conf)
    except ProviderError as e:
        msg = "مقدرتش أترجم. اتأكد من الإنترنت"
        log("quick failed", e)
        if do_speak:
            speak(msg, "ar")
        return {"ok": False, "error": msg, "detail": str(e)}
    d = {"ok": True, "src": src, "dst": dst, "text": text, "result": res, "provider": pid, "note": note}
    save_last(d)
    if do_speak:
        speak(res, dst)
    return d


def read_last():
    d = load_last()
    if not d or not d.get("result"):
        speak("مفيش ترجمة سابقة", "ar")
        return {"ok": False}
    speak(d["result"], d.get("dst") or detect_lang(d["result"]))
    return dict(d, ok=True)


# ------------------------------------------------------------------ dictionary
def strip_tashkeel(w):
    return TASHKEEL.sub("", w)


def _aspell_suggest(word, lang):
    """Returns (known, suggestions) or (None, []) when no spell checker/dictionary for the language."""
    for tool in ("hunspell", "aspell"):
        exe = shutil.which(tool)
        if not exe:
            continue
        try:
            if tool == "hunspell":
                dic = {"en": "en_US", "fr": "fr_FR", "ar": "ar"}[lang]
                r = subprocess.run([exe, "-d", dic, "-a"], input=word + "\n", capture_output=True, text=True, timeout=5)
            else:
                r = subprocess.run([exe, "-l", lang, "-a"], input=word + "\n", capture_output=True, text=True, timeout=5)
            if r.returncode != 0:
                continue
            for line in r.stdout.splitlines():
                if line.startswith(("*", "+", "-")):
                    return True, []
                if line.startswith("&"):
                    return False, [x.strip() for x in line.split(":", 1)[1].split(",")][:6]
                if line.startswith("#"):
                    return False, []
        except Exception:
            continue
    return None, []


def _wik_suggest(word, lang, n=5):
    try:
        out = json.loads(http("https://%s.wiktionary.org/w/api.php?%s" % (lang, urllib.parse.urlencode(
            {"action": "opensearch", "search": word, "limit": n, "format": "json"}))))
        return [x for x in out[1] if x.lower() != word.lower()][:n]
    except Exception:
        return []


def _wik_text(word, lang):
    base = "https://%s.wiktionary.org/w/api.php?" % lang
    try:
        out = json.loads(http(base + urllib.parse.urlencode({"action": "query", "prop": "extracts", "explaintext": 1, "titles": word, "format": "json", "redirects": 1})))
        for pg in out["query"]["pages"].values():
            if pg.get("extract", "").strip():
                return pg["extract"]
    except Exception:
        pass
    try:
        out = json.loads(http(base + urllib.parse.urlencode({"action": "parse", "page": word, "prop": "text", "format": "json", "redirects": 1, "disableeditsection": 1})))
        h = out["parse"]["text"]["*"]
        h = re.sub(r"(?s)<(script|style|table|sup)[^>]*>.*?</\1>", "", h)
        h = re.sub(r"</(p|li|h\d|div)>", "\n", h)
        t = html.unescape(re.sub(r"<[^>]+>", "", h))
        return re.sub(r"\n{3,}", "\n\n", t).strip()
    except Exception:
        return ""


def _en_entry(word):
    try:
        data = json.loads(http("https://api.dictionaryapi.dev/api/v2/entries/en/" + urllib.parse.quote(word)))
    except ProviderError:
        return ""
    lines, n = [], 0
    for e in data[:2]:
        ph = e.get("phonetic") or next((p.get("text") for p in e.get("phonetics", []) if p.get("text")), "")
        if ph:
            lines.append("النطق: " + ph)
        for m in e.get("meanings", []):
            lines.append("%s:" % m.get("partOfSpeech", ""))
            for i, d in enumerate(m.get("definitions", [])[:3], 1):
                lines.append("  %d. %s" % (i, d.get("definition", "")))
                if d.get("example"):
                    lines.append("     مثال: " + d["example"])
            syn = m.get("synonyms", [])[:5]
            if syn:
                lines.append("  مرادفات: " + "، ".join(syn))
        n += 1
    return "\n".join(lines)


SECT = {"en": ("English", "Anglais", "إنجليزية"), "fr": ("French", "Français", "الفرنسية"), "ar": ("Arabic", "Arabe", "عربية", "العربية")}


def only_language(t, lang):
    """Wiktionary pages hold many languages: keep just the section of the word's language."""
    parts = re.split(r"(?m)^== ([^=\n]+?) ==\s*$", t)
    if len(parts) < 3:
        return t
    keep = []
    for i in range(1, len(parts) - 1, 2):
        if parts[i].strip() in SECT[lang]:
            keep.append(parts[i + 1])
    return "\n".join(keep).strip()


def _datamuse(word):
    """Second English source: Datamuse (definitions taken from Wiktionary)."""
    try:
        data = json.loads(http("https://api.datamuse.com/words?" + urllib.parse.urlencode({"sp": word, "md": "d", "max": 1})))
    except Exception:
        return ""
    if not data or data[0].get("word", "").lower() != word.lower():
        return ""
    names = {"n": "اسم (noun)", "v": "فعل (verb)", "adj": "صفة (adjective)", "adv": "ظرف (adverb)", "u": ""}
    lines = []
    for i, d in enumerate(data[0].get("defs", [])[:6], 1):
        pos, _, txt = d.partition("\t")
        lines.append("%d. %s %s" % (i, names.get(pos, pos), txt.strip()))
    return "\n".join(lines)


def clean_wiki(t, limit=2200):
    t = "\n".join(l for l in t.split("\n") if "IPA(key)" not in l and not l.startswith(("Rhymes", "Dialectal variation", "Hyphenation", "Homophone")))
    t = re.sub(r"={2,}\s*([^=\n]+?)\s*={2,}", r"\n\1:", t)
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t if len(t) <= limit else t[:limit].rsplit("\n", 1)[0] + "\n..."


def lookup(word, lang=None, conf=None):
    """Dictionary: spelling check + meaning + translation. Returns a plain-text report."""
    conf = conf or load_conf()
    word = (word or "").strip()
    if not word:
        return "اكتب كلمة الأول."
    if len(word.split()) > 4:
        return "ده أكتر من كلمة. استخدم وضع الترجمة للجمل."
    auto = lang not in ("ar", "en", "fr")
    lang = lang if not auto else detect_lang(word)
    w = strip_tashkeel(word) if lang == "ar" else word
    out = ["الكلمة: %s  (اللغة: %s)" % (word, LANG_NAME[lang])]
    known, sugg = _aspell_suggest(w, lang)
    body = ""
    online_fail = False
    try:
        if lang == "en":
            body = _en_entry(w.lower())
            if not body:
                body = _datamuse(w.lower())
        if not body:
            body = clean_wiki(only_language(_wik_text(w, lang), lang))
            if not body and lang == "en" and auto and not AR_RE.search(w):
                b2 = clean_wiki(only_language(_wik_text(w, "fr"), "fr"))
                if b2:
                    lang, body = "fr", b2
                    out[0] = "الكلمة: %s  (اللغة: %s)" % (word, LANG_NAME[lang])
    except Exception as e:
        online_fail = True
    if lang == "ar" and len(body) < 120:
        try:
            more = clean_wiki(only_language(_wik_text(w, "en"), "ar"), 1500)
            if more:
                body = (body + "\n\n" if body else "") + "شرح بالإنجليزي من ويكاموس:\n" + more
        except Exception:
            pass
    if body:
        out.append("الإملاء: الكلمة صحيحة (موجودة في القاموس).")
        out.append("")
        out.append("المعنى:\n" + body)
    else:
        s2 = sugg or _wik_suggest(w, lang)
        out.append("الإملاء: ما لقيتش الكلمة، ممكن تكون مكتوبة غلط." if not online_fail else "ما قدرتش أوصل للقاموس. اتأكد من الإنترنت.")
        out.append("المعنى: ما لقيتش معنى للكلمة دي في مصادر القاموس (dictionaryapi وDatamuse وويكاموس)." if not online_fail else "المعنى: مش متاح دلوقتي لأن مصادر القاموس مش بترد.")
        if s2:
            out.append("اقتراحات: " + "، ".join(s2))
    # translation of the word into the other languages (lang may have been refined above)
    others = [x for x, _ in LANGS if x != lang]
    tr = []
    for o in others:
        try:
            r, pid, _ = translate(w, lang, o, conf.get("provider", "auto"), conf)
            tr.append("%s: %s" % (LANG_NAME[o], r))
        except Exception:
            pass
    if tr:
        out.append("")
        out.append("الترجمة:\n" + "\n".join(tr))
    return "\n".join(out)


def diagnose():
    """Real per-provider check, with the failure reason. Returns list of (id, ok, detail)."""
    conf, keys, res = load_conf(), load_keys(), []
    for pid, label, fn, need, _l in PROVIDERS:
        if not provider_ready(pid, keys, conf):
            res.append((pid, None, "مفيش مفتاح/إعداد"))
            continue
        try:
            r = fn("Hello", "en", "ar", keys, conf)
            res.append((pid, True, r))
        except Exception as e:
            res.append((pid, False, str(e)))
    return res


def providers_status():
    keys, conf = load_keys(), load_conf()
    return [(pid, label, provider_ready(pid, keys, conf)) for pid, label, _f, _n, _l in PROVIDERS]
