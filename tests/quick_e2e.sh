#!/usr/bin/env bash
# real xclip clipboard/primary + fake auto-tts that records what it was asked to say
set -u
T=$(mktemp -d); mkdir -p $T/bin $T/home; export HOME=$T/home TD_CONF=$T/c TD_CACHE=$T/k
cat > $T/bin/auto-tts <<'X'
#!/usr/bin/env bash
[ "$1" = speak ] && { echo "SPOKE: $(cat)" >> $TD_CACHE/spoken.txt; }
X
chmod +x $T/bin/auto-tts; export PATH=$T/bin:$PATH
P="$(cd "$(dirname "$0")/../payload" && pwd)"; mkdir -p $TD_CACHE
printf 'Good morning my friend' | xclip -selection clipboard
python3 $P/td_cli.py clip; sleep 1
printf 'مرحبا بكم في مصر' | xclip -selection primary
python3 $P/td_cli.py selection; sleep 1
python3 $P/td_cli.py last; sleep 1
printf '' | xclip -selection clipboard; xclip -selection clipboard -i < /dev/null
cat $TD_CACHE/spoken.txt
