# مترجم خالد

**من إنتاج خالد الشرقاوي**

ترجمة وقاموس بين العربي والإنجليزي والفرنسي، أونلاين، والنطق بترتيب المحركات:
Auto TTS، ثم Speech Dispatcher، ثم `espeak-ng` كآخر بديل.

**متجرّب على:** أوبونتو ٢٦ (MATE وGNOME/Wayland).

[English version](README.en.md)

## التثبيت (أمر واحد)

```bash
mkdir -p ~/khaled-translator && cd ~/khaled-translator && curl -sLO https://github.com/khaledalsharqaawy/khaled-translator/releases/latest/download/khaled-translator.zip && unzip -q -o khaled-translator.zip && bash khaled-translator/install.sh
```

أو لو نزّلت الـ zip بإيدك في `Downloads`:

```bash
cd ~/Downloads && unzip -o khaled-translator.zip && cd khaled-translator && bash install.sh
```

## الإزالة والفحص

```bash
bash install.sh --uninstall   # إزالة كاملة
bash install.sh --status      # الفحص
```

## الاختصارات

الاختصارات عامة في النظام، على MATE وGNOME/Wayland:

| الاختصار | بيعمل إيه |
| --- | --- |
| `Ctrl+Alt+1` | يفتح النافذة |
| `Ctrl+Alt+2` | يترجم اللي في الحافظة وينطقه (عربي يتحول إنجليزي، أي لغة تانية تتحول عربي) |
| `Ctrl+Alt+3` | يترجم النص المحدد وينطقه |
| `Ctrl+Alt+4` | يقرا آخر ترجمة تاني |

## إزاي بيتسجّل الاختصار

المثبّت بيختار طريقة التسجيل المناسبة للجلسة الحالية: إعدادات MATE القديمة أو GNOME
custom keybindings عبر `gsettings`. لو الاختصار المطلوب مستخدم في اختصارات النظام، بيحاول
`Super+Alt+`الرقم بدله. ولو عايز `Super+Alt` من الأول: `bash install.sh --alt-keys`.

في GNOME، بيضيف مساراته لقائمة الاختصارات المخصصة من غير ما يمسح الموجود. الإزالة الكاملة
تنظف اختصارات مترجم خالد من MATE وGNOME فقط، وتسيب اختصاراتك التانية.

بعد التثبيت على GNOME/Wayland، لو ما اشتغلتش فورًا، سجّل خروج وادخل تاني وجرب.

## الفحص والتشخيص

```bash
bash install.sh --status      # أو --doctor: بيعرض الطريقة والقيم اللي اتقرت تاني من gsettings
bash kt-keys.sh               # تشخيص الاختصارات
bash kt-keys-fix.sh           # إعادة تسجيل اختصارات GNOME بعد تثبيت البرنامج
bash kt-keys-fix.sh --alt-keys  # نفس الحاجة، بس باستخدام Super+Alt
```

## اختبار النطق

```bash
khaled-translator speech-test
```

بيشغّل جمل قصيرة بالعربي والإنجليزي والفرنسي عبر كل محرك موجود، من غير ما يغيّر إعدادات
أوركا أو `speech-dispatcher` أو إعدادات الصوت. و`--doctor` و`--status` بيعرضوا المحرك
ومساره، وحالة متغيرات جلسة GNOME.

## تعارض الاختصارات

لو برنامج عنده نفس الاختصار (مثلا Writer في LibreOffice بيستخدم `Ctrl+Alt+1..4` للعناوين)
ممكن يحصل تعارض حسب النظام والبرنامج.

## النافذة

كل الخانات ليها أسماء عربي وإنجليزي لأوركا.

- **أول خانة:** الوضع (الترجمة أو القاموس). بالأسهم تبدّل.
- **الترجمة:** Tab بالترتيب: مصدر الترجمة، من لغة، إلى لغة، النص، موافق، النتيجة، انطق، انسخ.
- **القاموس:** الكلمة الأولى، الكلمة التانية (اختياري)، لغة الكلمة (تلقائي)، ابحث، النتيجة.
- `Shift+Tab` يرجّع للخانة اللي قبلها، و`Escape` يقفل.
- القاموس بيقولك الإملاء (صح أو اقتراحات) والمعنى والترجمة للغتين التانيتين.

## المصادر

**من غير مفتاح:** جوجل (طريقة غير رسمية)، MyMemory، Lingva.

**بمفتاح:** مايكروسوفت Azure، DeepL، جوجل كلاود، وLibreTranslate بعنوانك. المفتاح من زرار
«مفاتيح المصادر» أو `khaled-translator set-key azure`. بيتحفظ في ملف خاص بيك بس، عمره ما
يتبعت في شات.

لو المصدر المختار وقع بيجرب اللي بعده ويقولك.

**ملاحظة:** MyMemory ضعيف في الجمل القصيرة جدا وفي الكلمات المفردة. الجودة الأحسن من جوجل
أو مصدر بمفتاح.

## الأوامر من الطرفية

```bash
khaled-translator window | clip | selection | last | providers | define كلمة | translate en ar "text"
```

## القاموس

القاموس بيستخدم `dictionaryapi.dev` للإنجليزي وويكاموس (ويكيبيديا) للعربي والفرنسي، ومحتاج
إنترنت.

## الترخيص

الكود من إنتاج خالد الشرقاوي — كل الحقوق محفوظة.
