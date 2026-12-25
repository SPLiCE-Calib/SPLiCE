# SPLiCE in Docker (GNU Octave, no MATLAB)

The image runs `main_SPLiCE_extrinsic.m`, Parts 1-7, in GNU Octave. The recordings of the paper are
not public, so the demo uses **simulated** recordings with a known extrinsic.

```
docker build -t splice:demo .
docker run --rm splice:demo                                            # demo, 15 recordings
docker run --rm -e SEEDS=20 splice:demo                                # the 60 recordings of the log
docker run --rm splice:demo python3 docker/run_demo.py --full          # and other settings
docker run --rm splice:demo python3 docker/run_demo.py --sets first-guess   # initial guess of commit 4a9efb8
docker run --rm splice:demo octave-cli --norc --path /splice docker/check_height.m   # sensor height, scale
docker run --rm splice:demo python3 docker/check_crop.py               # principal point and cropped images
docker run --rm splice:demo bash docker/check_unmodified.sh            # the released script without any change
docker run --rm splice:demo python3 docker/images_test.py              # rendered images, Python line scripts
```

The exit code of the demo is 0 if the working parts work (W1-W3 in its output). The criteria C1 and C2,
fixed before the first run, are printed with their limits; `-e STRICT=1` makes them count as well.
Add `-e OUT_DIR=/out -v "$PWD/out:/out" --user "$(id -u):$(id -g)"` to keep the values of each run.

## One recording: simulated or your own

```
mkdir -p rec
alias splice='docker run --rm --user "$(id -u):$(id -g)" -v "$PWD/rec:/rec" splice:demo'
splice python3 docker/recording.py simulate /rec --config A --seed 0   # example with known truth
splice python3 docker/recording.py run /rec                            # released script on a copy of it
```

The first command shows all files that are needed. For your own recording, put your files in their place
and delete `truth.json`; `run` then prints R and t only.

| File in `rec/` | Content |
|---|---|
| `data/input_calibrationboard/1118-3/multiranger_data_with.txt` | One row per ToF sample, comma separated: distance (mm), two columns that are not used, time stamp (ms, 13 digits), 1 if an image belongs to this sample, else 0. The first row must be a good sample with the board closed (it is used as d0), and the board must open far enough for the beam to pass the end of the grid (a jump of more than 200 mm). |
| `data/output_image/1118-3/undistorted/img_<time stamp>.jpg` | Undistorted images. Parts 1-7 only use their names. |
| `data/output_image/1118-3/selected/2Dlines/img_<time stamp>.txt` and the same file in `ForDrawing/s3-line/` | Lines of one image, one per row, `x1 y1 x2 y2` in pixels. Rows 1-3: vertical lines in the order of the 3D points, so the hinge first, then the middle, then the far edge. Then the horizontal lines; Stage 2 uses the last two rows. |
| `guess.txt` | Three rows, four numbers: `R_init` and `t_init` (mm), from the LiDAR to the camera. |
| `K.txt` | Camera matrix that belongs to the images in which the lines were found (optional; default: `K` of the main script). |

Frames where the board is still closed must not be used: the slope in Part 2 is then infinite.

**Initial guess.** Measure it. In the frames used here (LiDAR: x forward, y left, z up; camera: x right,
y down, z forward) a camera that looks along the beam has `R_init = [0 -1 0; 0 0 -1; 1 0 0]`. The first
version of the main script (commit 4a9efb8) had a guess of this kind,
`R_init = [0.25 -1 0; 0.2 0.08 -1; 0.97 0 0]`, `t_init = [10; 0; 0]`. With the identity and zero of the
current version all points have depth 0 and the cost is not a number.

**Height of the sensor.** The board's vertical lines are parallel to the z axis of the LiDAR, so moving
the LiDAR along this axis leaves both costs unchanged. This part of the translation stays what the guess
says: measure it with care.

**Scale.** `R` is not forced to be a rotation, and the costs do not change if `R` and `t` are multiplied
by the same number. `recording.py` divides both by the mean length of the first two columns and takes the
nearest rotation.

## In MATLAB

We did not have MATLAB. `simulate` and `run` also write `rec/run_splice.m`, the released Parts 1-7 with the
paths, `R_init`, `t_init` and `K` of the folder. To compare MATLAB's own `lsqnonlin` with our stand-in,
start with a fresh folder from `simulate`, and then:

```
addpath('<this repository>'); cd('<rec>'); run_splice        % writes RT.txt
```
```
splice python3 docker/recording.py judge /rec                # errors against the known extrinsic
```

Part 1 overwrites its input and Part 2 appends to its output, so use a fresh folder for each run. The script
defines a function in the middle, which MATLAB accepts since R2024a according to its documentation.

## What is changed at run time

No file of the repository is changed. A copy of the main script gets:
- the folder instead of `/home/minjikim/calibration`;
- one date and one set of names: `0822-6` becomes `1118-3`, `finalselected` becomes `finaldata`, and
  `calculated_3Dpoints.txt` becomes `calculated_3Dpoints_for_video.txt`;
- the initial guess, and `K` where a check asks for it;
- lines that save the result, instead of Part 8 (the figures).

`octave_shims/` has small stand-ins, written by us, for functions that Octave does not have or that behave
differently: `lsqnonlin` (Levenberg-Marquardt with the documented defaults of MATLAB), `optimoptions`,
`readmatrix`, `writematrix`, `insertShape`, and an `fprintf` that writes to the file at once. Results that
depend on the solver may differ in MATLAB.

## Other files

- `simulate.py`: the simulator. ToF noise (3 mm), line noise (1 px), errors of the initial guess (8 deg,
  20 mm) and the camera poses are our own choice.
- `pipeline.py`: runs the script and compares with the known extrinsic.
- `reference.py`: our own version of Eq. (9) and Eq. (13) of the paper, only for comparison.
- `REPLICATION_LOG.md`: what we did and all results.
