K=$1; G="python3 -I $K/gearmodkit/kit/tools/gmk.py"; W=$(mktemp -d); cp -r /tmp/w/live5/MP566 $W/P; cd $W/P; echo "## kit $(git -C $K rev-parse --short HEAD)"; shift
echo "\$ gmk.py os-pick $*"; timeout ${T:-170} $G os-pick "$@" 2>&1 | cut -c1-900; echo "rc=${PIPESTATUS[0]}"
