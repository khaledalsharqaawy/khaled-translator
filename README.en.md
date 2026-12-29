# Khaled Translator

[النسخة العربية](README.md)

**By Khaled Alsharqaawy**

Translation and a dictionary between Arabic, English and French, online, with speech through this order of engines: Auto TTS, then Speech Dispatcher, then `espeak-ng` as the last resort.

**Tested on:** Ubuntu 26 (MATE and GNOME/Wayland).

## Installation (one command)

```bash
mkdir -p ~/khaled-translator && cd ~/khaled-translator && curl -sLO https://github.com/khaledalsharqaawy/khaled-translator/releases/latest/download/khaled-translator.zip && unzip -q -o khaled-translator.zip && bash khaled-translator/install.sh
```

Or if you downloaded the zip yourself into `Downloads`:

```bash
cd ~/Downloads && unzip -o khaled-translator.zip && cd khaled-translator && bash install.sh
```

## Removal and checking

```bash
bash install.sh --uninstall   # full removal
bash install.sh --status      # the check
```

## Shortcuts

The shortcuts are system-wide, on MATE and GNOME/Wayland:

| Shortcut | What it does |
| --- | --- |
| `Ctrl+Alt+1` | Opens the window |
| `Ctrl+Alt+2` | Translates what is in the clipboard and speaks it (Arabic becomes English, any other language becomes Arabic) |
| `Ctrl+Alt+3` | Translates the selected text and speaks it |
| `Ctrl+Alt+4` | Reads the last translation again |

## How the shortcut is registered

The installer picks the registration method that suits the current session: the old MATE settings, or GNOME custom keybindings through `gsettings`. If the requested shortcut is already used by system shortcuts, it tries `Super+Alt+` the same number instead. And if you want `Super+Alt` from the start: `bash install.sh --alt-keys`.

On GNOME it adds its paths to the custom shortcut list without erasing what is already there. A full removal cleans Khaled Translator's shortcuts from MATE and GNOME only, and leaves your other shortcuts alone.

After installing on GNOME/Wayland, if it does not work immediately, log out and back in, then try again.

## Checking and diagnosis

```bash
bash install.sh --status        # or --doctor: shows the method and the values read back from gsettings
bash kt-keys.sh                 # shortcut diagnosis
bash kt-keys-fix.sh             # re-register the GNOME shortcuts after installing the program
bash kt-keys-fix.sh --alt-keys  # the same, using Super+Alt
```

## Testing speech

```bash
khaled-translator speech-test
```

It plays short sentences in Arabic, English and French through every available engine, without changing Orca's settings, `speech-dispatcher` or the sound settings. `--doctor` and `--status` show the engine and its path, and the state of the GNOME session variables.

## Shortcut conflicts

If another program uses the same shortcut (for example Writer in LibreOffice uses `Ctrl+Alt+1..4` for headings), a conflict can happen depending on the system and the program.

## The window

Every field has an Arabic and an English name for Orca.

- **First field:** the mode (translation or dictionary). Use the arrow keys to switch.
- **Translation:** Tab in order: translation source, from language, to language, the text, OK, the result, speak, copy.
- **Dictionary:** the first word, the second word (optional), the word's language (automatic), search, the result.
- `Shift+Tab` goes back to the previous field, and `Escape` closes.
- The dictionary tells you the spelling (correct, or suggestions), the meaning, and the translation into the other two languages.

## Sources

**Without a key:** Google (an unofficial method), MyMemory, Lingva.

**With a key:** Microsoft Azure, DeepL, Google Cloud, and LibreTranslate at your own address. The key is entered from the "Source keys" button or with `khaled-translator set-key azure`. It is stored in a file of your own only, and is never sent in a chat.

If the chosen source is down it tries the next one and tells you.

**Note:** MyMemory is weak on very short sentences and on single words. Quality is better from Google or from a source with a key.

## Commands from the terminal

```bash
khaled-translator window | clip | selection | last | providers | define word | translate en ar "text"
```

## The dictionary

The dictionary uses `dictionaryapi.dev` for English and Wiktionary (Wikipedia) for Arabic and French, and needs the internet.

## License

Code by Khaled Alsharqaawy — all rights reserved.
