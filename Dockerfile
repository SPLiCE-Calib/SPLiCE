# SPLiCE (IROS 2025): single-point LiDAR / camera calibration, run with GNU Octave.
# The recorded data of the paper is not public, so the demo uses SIMULATED data.
#
#   docker build -t splice:demo .
#   docker run --rm splice:demo          # demo: 5 recordings for each of the configurations A, C, D
#
# docker/README.md: file format, your own recording, other checks.
FROM ubuntu:24.04
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      octave octave-optim octave-statistics octave-image \
 && rm -rf /var/lib/apt/lists/*
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      python3-numpy python3-scipy python3-opencv python3-pil python3-matplotlib gnuplot-nox fonts-freefont-otf \
 && rm -rf /var/lib/apt/lists/*
RUN useradd -m demo && mkdir -p /home/minjikim && chown demo /home/minjikim
WORKDIR /splice
COPY . /splice
USER demo
CMD ["python3", "docker/run_demo.py"]
