#!/bin/bash
# Run the released scripts WITHOUT any change on simulated files placed in the
# authors' absolute paths (/home/minjikim/calibration), and show where they stop.
set -u
here="$(cd "$(dirname "$0")" && pwd)"
repo="$(dirname "$here")"
rm -rf /home/minjikim/calibration
python3 - "$here" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
from simulate import simulate
simulate("/home/minjikim/calibration", "A", seed=0, links=True)
PY
run() { timeout 300 octave-cli --no-gui --quiet --norc --path "$repo" --path "$here/octave_shims" --eval "$1" 2>&1; }
echo "=== 1. main_SPLiCE_extrinsic.m, unmodified"
run "set(0,'defaultfigurevisible','off'); main_SPLiCE_extrinsic" | grep -v 이미지 | tail -12
echo "=== 2. main_ransac_calibratoinboard_lines.m: functions it needs that exist nowhere in the repository"
for f in Fn_Rotation_Between_2_Coord_Syst_angles Fn_GetLineClustering_GivenRotation \
         plot_vertical_dominant_plane plot_image_Gaussian_sphere_ICL_NUIM plot_unit_sphere; do
  n=$(find "$repo" -name "$f*" -not -path '*/docker/*' | wc -l)
  u=$(grep -rlE "^[^%]*$f" "$repo" --include='*.m' --exclude-dir=docker | sed "s|$repo/||" | tr '\n' ' ')
  echo "$f: files=$n used_in: $u"
done
echo "=== 3. names used in Part 8 of the main script and their definitions"
grep -nE 'R_optimized0|t_optimized0' "$repo/main_SPLiCE_extrinsic.m"
echo "=== 4. callers of function_error_wieght"
grep -rnE 'function_error_wieght' "$repo" --include='*.m' --exclude-dir=docker || echo none
