---
venue: IROS
year: 2025
repo: SPLiCE-Calib__SPLiCE
url: https://github.com/SPLiCE-Calib/SPLiCE
commit: 68794e2
paper: "SPLiCE: Single-Point LiDAR and Camera Calibration & Estimation Leveraging Manhattan World"
languages: MATLAB, Python
ros: none
upstream_docker: none
replication_files: Dockerfile, .dockerignore, docker/ (README.md, run_demo.py, recording.py, simulate.py, pipeline.py, reference.py, images_test.py, check_crop.py, check_unmodified.sh, check_height.m, octave_shims/)
base_image: ubuntu:24.04
gpu_required: "no"
data: synthetic (the authors' recordings are not public)
demo: Parts 1-7 of the released main script in Octave on simulated recordings with a known extrinsic (configurations A, C, D; 5 recordings each by default, 20 each for the results below)
run_command: docker build -t splice:demo . && docker run --rm splice:demo
result: partial
result_detail: "SIMULATED data only, our criterion was not met: released Stage 2 gives a median reprojection error of 34.6 / 6.4 / 10.6 px in A / C / D (paper, without the MW step: 4.36 / 3.34 / 4.53 px on real data); the current main script stops at its own initial guess (NaN; its first version, commit 4a9efb8, had another one); with our stand-in solver t stays at the initial guess (moves < 0.1 mm); the paper's Manhattan-world step is not in the repository"
fixes: "initial guess supplied (identity and t = 0 give NaN); absolute paths and the two different dates and folder names joined; two undefined names in Part 8 supplied; Octave stand-ins for lsqnonlin, optimoptions, readmatrix, writematrix, insertShape and flushing fprintf; simulator in the authors' file format"
image_size: 1.68 GB
build_minutes: 4
work_minutes: 80
date: "2026-12-25"
---

## Summary

SPLiCE estimates the pose of a single-point ToF sensor relative to a camera with a board that turns like a door. The repository has the code but no recordings, and the paper's last step (Manhattan-world refinement, Eq. 13) is not in it. The released two-stage optimisation was run in GNU Octave on **simulated** recordings with a known extrinsic. It runs once an initial guess is supplied, but it does not reach the error level of the paper on this data: result `partial`. The demo prints each criterion with its limits; its exit code only covers the working parts (`STRICT=1` covers all).

MATLAB was not used. `lsqnonlin` is a stand-in written from MATLAB's documented defaults, so solver-dependent numbers may differ in MATLAB.

## Repository

- `main_SPLiCE_extrinsic.m` (Parts 1-8), `error_function_with.m` (Stage 1), `function_error_second.m` (Stage 2), `find_x1.m`, `projection.m`; `function_error_wieght.m` is called nowhere.
- `dist_line_detection/`: Python scripts for undistortion, Hough and LSD lines, MATLAB scripts to sort them.
- `main_ransac_calibratoinboard_lines.m`: figure of the Manhattan frame of one image.
- Third-party code keeps its own licence: two copies of `lsd_1.6` in `forDrawingFigures/` (AGPL v3). The repository itself has no licence file.

**Data search.** Looked at: the whole tree, all commits, the only branch, releases (none), issues and pull requests (none), the first author's fork, the project page repository, the paper and the supplement. No recording was found. The project page says the dataset "will be released upon acceptance". Missing, with the names the scripts use: `input_calibrationboard/1118-3/multiranger_data_with.txt`, `output_image/1118-3/undistorted/*.jpg`, `ForDrawing/s3-line/*.txt`, `output_image/1118-3/selected/2Dlines/*.txt`, and `output_image/0822-6/...` for Parts 6-8.

## Steps

1. Read the paper (author-hosted PDF; Tables II and III also read from the page image) and the supplement.
2. Wrote the pass criterion before the first run, and did not change it: medians over 20 seeds in each of A, C, D after Stage 2: reprojection <= 4.53 px, rotation <= 2.72 deg per axis and translation <= 18.7 mm per axis (the worst "SPLiCE w/o MW" values of Tables II and III).
3. Wrote a simulator in the authors' file format: board 750 x 520 mm with 300 mm grid and hole, 10 Hz ToF in whole mm, 20 s still and three swings, 24 image/LiDAR pairs, `K` of `undistort.py`. **Chosen by us, not given in the paper:** ToF noise 3 mm, line end point noise 1 px, initial guess wrong by 8 deg and 20 mm, camera poses of A, C, D.
4. First runs used one frame only: Part 2 leaves its file open and Part 4 reads it. MATLAB flushes such writes, Octave does not. Fixed in our `fprintf` stand-in; not a fault of the authors.
5. Ran the unmodified script, the 60 nominal runs, the sensitivity sets (10 seeds each), rendered images through the authors' Python line scripts, and Part 8.
6. For comparison only, wrote our own version of Eq. (9) and Eq. (13) (`docker/reference.py`). On exact points and lines the robust version returns the true rotation in 8 of 9 runs, but not the height of the LiDAR (finding 4). After the first runs we added a variant that also stays near the measured initial guess (this is not in the paper).

**What had to be changed in the main script** (in a copy, at run time): `/home/minjikim/calibration`; `R_init`, `t_init`; for Part 8, `R_optimized0` and `t_optimized0`. Date `0822-6` (Parts 6-8) becomes `1118-3` (Parts 1-5), `finalselected` becomes `finaldata`, and `calculated_3Dpoints.txt` becomes `calculated_3Dpoints_for_video.txt`. (In the first runs links did the same; a repetition with the replaced names gave the same table.)

## Result

Reprojection error of the three points [px]. The paper's values are from real recordings, ours from simulation, so they are not directly comparable.

| | A | C | D |
| --- | --- | --- | --- |
| Paper, SPLiCE w/o MW (Table II) | 4.36 | 3.34 | 4.53 |
| Paper, SPLiCE (Table II) | 3.24 | 2.59 | 2.95 |
| Simulated: initial guess | 21.03 | 20.16 | 17.45 |
| Simulated: released Stage 1 | 14.91 | 11.80 | 10.41 |
| **Simulated: released Stage 2** | **34.59** | **6.35** | **10.55** |
| Simulated: own Eq. (9) as printed (plain squares) | 455.82 | 53.09 | 75.77 |
| Simulated: own Eq. (9), robust loss, near initial guess | 4.98 | 6.61 | 2.83 |
| Simulated: the same + Eq. (13) | 4.94 | 6.77 | 3.53 |

```
SIMULATED data. Medians over seeds; px = RMS reprojection error of the three points,
deg/mm = largest per-axis median, moved = change of t from the initial guess [mm]
set               cfg stage                       n        px     deg        mm        moved   |r1|
nominal           A   initial                    20     21.03    5.27      11.9       0.0000  1.000
nominal           A   released stage 1           20     14.91    5.19      11.9       0.0002  1.012
nominal           A   released stage 2           20     34.59   11.66      14.7       0.0007  1.013
nominal           C   initial                    20     20.16    4.44       8.7       0.0000  1.000
nominal           C   released stage 1           20     11.80    4.40       8.8       0.0001  1.014
nominal           C   released stage 2           20      6.35    2.52      10.1       0.0002  1.020
nominal           D   initial                    20     17.45    5.09      14.3       0.0000  1.000
nominal           D   released stage 1           20     10.41    5.25      14.1       0.0002  1.009
nominal           D   released stage 2           20     10.55    5.26      14.7       0.0002  1.022
```

Limits: 4.53 px, 2.7163 deg, 18.7 mm. The translation limit is met in all three configurations (see finding 2), the rotation limit in C, the reprojection limit in none. So the criterion is **not met** in A, C and D.

A second run of the 60 recordings gave the same table. Our own version of Eq. (9), with robust loss and near the initial guess, meets all three limits only in D (A: 4.98 px and 19.9 mm; C: 6.61 px and 26.4 mm). So the criterion is hard at our noise level, and not all of the difference can be put on the released code.

### Findings about the released code

1. **The script stops at its own initial guess.** With `R_init = I`, `t_init = 0` and points with z = 0 (`main_SPLiCE_extrinsic.m:350-354` and `381-385`), all points have depth 0, so the first cost is NaN. This holds for any axis convention, because z = 0 is fixed in the code. The paper uses a measured initial guess, and the first version of the script in this repository (commit 4a9efb8, lines 297-301) had one: `R_init = [0.25 -1 0; 0.2 0.08 -1; 0.97 0 0]`, `t_init = [10; 0; 0]`. With it the script runs to the end (10 of 10 simulated recordings). It belongs to the authors' own setup, and is about 15 deg away from our simulated poses.
2. **The translation stays at the initial guess.** Each cost function returns one number (the sum), and lengths are in mm while the entries of R are about 1, so nearly the whole step goes to R. In the 60 nominal runs t moved by at most 0.083 mm, for an initial error of 20 mm. The same code with lengths in metres does move t (median about 33 mm in Stage 1), but not towards the truth (largest per-axis error 38 mm in A and 32 mm in C, against 12 and 9 mm at the start). So the released translation meets the 18.7 mm limit only because the initial guess does. With the solver of Octave's `optim` package t did move, but the results were much worse (Stage 1: 131 and 96 px in A and C).
3. **R is not a rotation.** Its third column is multiplied by z = 0 and never changes; the common scale of R and t is also free (both costs stay zero for 1.7 R, 1.7 t). The script notes that R is not constrained, and prints it without normalisation. The result stored in the first version (`R_optimized`, commit 4a9efb8, line 379) shows the same in MATLAB: its third column is still that of `R_init`, (0, -1, 0), and its first column has length 1.11.
4. **The height of the LiDAR cannot be found from Eq. (9).** Moving the LiDAR 100 mm along its z axis leaves both released costs at zero on exact data (`check_height.m`): the points stay on the vertical lines, and the projected line keeps its vanishing point. This also holds for the equation in the paper, so this component has to come from the initial guess. The paper assumes that the rotation axis of the board is parallel to the z axis of the LiDAR, and says that the initial guess is measured by hand and that the height of the Crazyflie is measured for the ground truth.
5. **Stage 2 replaces the cost of Stage 1.** Eq. (9) adds both terms. With the true rotation, Stage 2 alone does not depend on t (exact data: cost ~1e-20 after moving 10 mm in x or y), so it cannot correct a wrong t. With a wrong rotation its cost does change with t.
6. **Does Stage 2 help?** Mixed: better than Stage 1 in 6, 12 and 6 of 20 seeds (A, C, D). It is unstable when the board is nearly closed, because the vanishing point is then far away; using only frames opened by 20 deg or more gives 7.69 px (A) and 3.94 px (C).
7. **`K` does not match the cropped images.** `undistort.py` cuts the image to the region (11, 12, 300, 226), and `crop.py` cuts the bottom to the 195 x 300 of `imagesize`, but the main script uses `K` from before the crop. If the lines come from those images, the principal point is 11 and 12 px off. On exact simulated data this alone gives about 5 deg of rotation error with our own solver (0.01-0.05 deg with the shifted `K`). The released two stages, started at the true extrinsic, end 4.4-4.7 deg away from it with `K` as released, and 0.1-0.2 deg away with the shifted `K` (`check_crop.py`, 5 recordings per configuration). The reprojection error hardly shows it (1.0-1.8 px after Stage 2), because the rotation makes up for the shift. We found no place where the lines are moved back: the Hough script and `main_change_houghresult.m` (300 x 226) work in the cropped image, and `x2-10` in Part 8 only moves the drawing of the initial guess. If the lines came from images that were not cropped, `K` would be right.
8. **Order of the lines.** The first 3D point is the hinge. In the paper's figures the hinge is on the right, so row 1 must be the right line, while `arrange.m` puts the leftmost line first. With that order the results are unusable (over 150 px). The initial guess of commit 4a9efb8 also puts the hinge on the right side of the image. If the hinge were on the left, `arrange.m` would be right. The needed order is not documented; the lines may have been put in order by hand.
9. **A closed frame stops the run.** If a used frame has exactly the distance of the first sample, the slope in Part 2 is infinite and the cost is NaN (all 20 runs with such a frame).
10. **Differences from the paper in Parts 1-2:** d0 is the first sample (the 10-sample mean is computed but unused; the paper averages 20 s), d_end is one sample instead of an average, and the incidence angle alpha is not used.
11. **Missing code:** the Manhattan-world refinement (Eq. 13), the filter of Eq. (7), PLO and the OptiTrack comparison. `Fn_Rotation_Between_2_Coord_Syst_angles`, `Fn_GetLineClustering_GivenRotation`, `plot_vertical_dominant_plane` and `plot_image_Gaussian_sphere_ICL_NUIM` are called but not included, so the Manhattan-frame script cannot run.
12. With the two undefined names supplied, Part 8 runs and writes 24 images and 24 `opti_1` files; the `opti_2` files are empty because that loop is commented out.

### The paper's other claims, on simulated data

- **Manhattan-world step improves rotation:** not confirmed with our own version. It was better in 12, 12 and 8 of 20 seeds. It did help where the starting rotation was bad (5 deg to 1.0-1.8 deg in the `K` test).
- **More pairs help (Fig. 11):** same direction for Stage 2. 6 against 24 pairs, same 10 seeds: 355 and 23 px (A), 13.0 and 8.3 px (C).

### Rendered images

The authors' undistortion, Hough and LSD scripts run after changing their two paths, and give the region noted in `undistort.py`. All six lines were found by Hough in 3 to 14 of 24 images per recording, with 0.62-0.73 px line error. The authors selected lines by hand; we took the Hough line nearest to the true one. The calibrations from these few frames vary a lot (Stage 2 between 3.5 and 7047 px).

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/SPLiCE-Calib__SPLiCE.git
cd SPLiCE-Calib__SPLiCE
docker build -t splice:demo .
docker run --rm splice:demo          # 60 recordings, roughly 10 min on 2 CPUs
```

This is the setup of the first runs. With the files next to this log, the same 60 recordings are
`docker run --rm -e SEEDS=20 splice:demo`; the default is 5 recordings per configuration. `docker/README.md` lists the other
commands, the file format, and how to use an own recording or MATLAB.

The exit code of the demo covers three working parts: the released script runs to the end (W1), the three 3D points of each image are 300 mm apart (W2), and both stages lower their cost (W3). These checks were added after the results were known. W2 first asked for 3D points within 15 mm of the simulated board; this failed (up to 22.8 mm, because one noisy distance at the end of the grid fixes the position of the hinge), so that distance is now only printed. The limits of the criterion in step 2 were not changed.

## Limitations / notes

- All numbers of ours are from simulated data. They say how the released code behaves, not what the authors measured.
- The released code may not be the exact version used for the paper. Whether the authors used other initial values, frames or units is not known.
- Judging is favourable to the released code: scale and sign are normalised and R is replaced by the nearest rotation before the angle and translation are compared.
- No file of the authors was changed.
- Docker ran with `--cpus=2`, CPU only, on a computer that was busy with other work, so run times are only indicative.

## Reviewer note (2026-12-25)

- Tested again with a separate Python version of both costs on exact data (five board angles, own poses): R = I, t = 0 gives NaN; moving the sensor 100 mm along its z axis, or multiplying R and t by 1.7, leaves both costs at zero; moving t by 10 mm in x and y leaves only the Stage 2 cost at zero. Finding 5 said that Stage 2 does not depend on t "at all"; this only holds for the true rotation, and the text was corrected.
- Finding 7 is supported by the repository itself: `undistort.py` notes the region (11, 12, 300, 226), `crop.py` removes 31 rows, and the result, 300 x 195, is the `imagesize` of the main script, while `K` is the matrix from before the crop.
- That the criterion was not met comes from simulated data with noise, poses and initial errors chosen here, and from a stand-in for MATLAB's solver. It is no evidence against the numbers of the paper, which come from real recordings.
- `partial`: the released two-stage code runs with an initial guess supplied, but without the recordings and the Manhattan-world step no result of the paper could be checked.
