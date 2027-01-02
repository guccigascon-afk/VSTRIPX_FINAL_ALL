#!/bin/bash
# real music used by grid.py / alias.py / lin.py / crest.py (free recordings, not committed). Run in this folder; needs curl + ffmpeg
mkdir -p music; cd music; U=https://raw.githubusercontent.com/librosa/data/main/audio
for f in "admiralbob77_-_Choice_-_Drum-bass.hq.ogg" "Hungarian_Dance_number_5_-_Allegro_in_F_sharp_minor_%28string_orchestra%29.hq.ogg" "Kevin_MacLeod_-_Vibe_Ace.hq.ogg" "Kevin_MacLeod_-_P_I_Tchaikovsky_Dance_of_the_Sugar_Plum_Fairy.hq.ogg" "sorohanro_-_solo-trumpet-06.hq.ogg"; do curl -sSfLO "$U/$f"; done
# both MacLeod files map to one name: the LAST one (Vibe Ace) is what was measured on 18/12
for f in *.ogg; do ffmpeg -v error -y -i "$f" -ac 1 -ar 48000 -c:a pcm_f32le "$(echo $f|cut -c1-12|tr -c 'A-Za-z0-9\n' _).wav"; done; rm -f *.ogg; ls -la
