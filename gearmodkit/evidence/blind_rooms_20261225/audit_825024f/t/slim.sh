# the slim package a user installs: make a bridge project, then ask for the wrapper evidence the release needs
for d in slimO slimN; do R=/home/claude/scratchV/$d/x; rm -rf $R; mkdir $R; cd $R; unzip -q ../s.zip; K=$R/gear-mod-kit/kit; echo "=== $d"
ls $R/gear-mod-kit | tr '\n' ' '; ls $R/gear-mod-kit/VDL_COMP_DSP_Base_1_0_4 | tr '\n' ' '; echo
python3 -I -B $K/tools/gmk.py init $R/proj --comp-base 2>&1 | tail -4 | cut -c1-300; echo "init rc ${PIPESTATUS[0]}"; ls $R/proj/dsp 2>/dev/null | tr '\n' ' '; echo
F=/home/claude/scratchV/wz/gearmodkit/fixtures/handwritten_ref; mkdir -p $R/proj; 
( cd $R/proj; printf '.section MAIN 1\nR0 R 10k 1=IN 2=A\nP1 POT 10k HI=A W=OUT LO=0V\nR1 R 100k 1=OUT 2=0V\nC1 C 1n 1=OUT 2=0V\nD1 DIODE 1N4148 A=OUT K=0V\nD2 DIODE 1N4148 A=0V K=OUT\n' > c.net; printf '# name\texpr\tsource\tstatus\tvalue\n' > map.tsv
timeout 100 python3 -I -B $K/tools/gmk.py dk bridge c.net --models $K/models/audio_std.lib --map map.tsv --in IN --out OUT --gnd 0V --config MAIN=P1=0.5 --name syn --os 2 --outdir dsp 2>&1 | tail -3 | cut -c1-300; echo "bridge rc ${PIPESTATUS[0]}"
echo "--- wrapper_check.py"; timeout 60 python3 -I -B $K/tools/extra/wrapper_check.py dsp --juce /tmp --root . 2>&1 | tail -3 | cut -c1-300; echo "rc ${PIPESTATUS[0]}"
echo "--- release gate, wrapper line"; timeout 100 python3 -I -B $K/tools/gmk.py check --release 2>&1 | grep "^wrapper" | cut -c1-300
echo "--- cmake configure"; timeout 100 cmake -S dsp -B /home/claude/scratchV/$d/cm > cm.log 2>&1; echo "cmake rc $?"; grep -i error -A4 cm.log | head -6 ); done
