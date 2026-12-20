#!/bin/bash
# Called by user_data while it holds the work lock. Failures are uploaded, never hidden.
set -uo pipefail

# shellcheck disable=SC1091
. /etc/argos/session.env
# shellcheck disable=SC1091
. /opt/argos/machine/pins.env

results=/opt/argos/results
logs=/opt/argos/logs
mkdir -p "$results" "$logs"
status=ok
pull_seconds=0

publish() {
  find "$1" -type f -printf '%P\n' | while read -r file; do
    /usr/local/sbin/argos-upload "$1/$file" "$2/$file" || echo "upload failed: $2/$file"
  done
}

fetch_ffmpeg() {
  mkdir -p /opt/argos/ffmpeg
  curl -fsSL --retry 3 --max-time 600 "$FFMPEG_URL" -o /opt/argos/ffmpeg.tar.xz
  echo "$FFMPEG_SHA256  /opt/argos/ffmpeg.tar.xz" | sha256sum --check -
  tar -xJf /opt/argos/ffmpeg.tar.xz -C /opt/argos/ffmpeg --strip-components=2 --wildcards '*/bin/ffmpeg'
}

prepare() {
  set -e
  if ! command -v docker >/dev/null; then
    apt-get -o DPkg::Lock::Timeout=600 update
    apt-get -o DPkg::Lock::Timeout=600 install -y docker.io
  fi
  nvidia-ctk runtime configure --runtime=docker
  systemctl restart docker
  local started=$SECONDS
  docker pull "$CARLA_IMAGE"
  docker pull "$RUNNER_IMAGE"
  echo $((SECONDS - started)) >/run/argos/pull-seconds
  docker network create argos
  case ",$ARGOS_RUN," in
    *,t01,*) fetch_ffmpeg ;;
  esac
  docker run -d --name carla --network argos --runtime=nvidia \
    -e NVIDIA_VISIBLE_DEVICES=all -e NVIDIA_DRIVER_CAPABILITIES=all \
    "$CARLA_IMAGE" bash CarlaUnreal.sh -RenderOffScreen -nosound
  docker run --rm -v /opt/argos/vision:/app -v argos-venv:/venv -e UV_PROJECT_ENVIRONMENT=/venv -e UV_PYTHON_DOWNLOADS=never -w /app \
    "$RUNNER_IMAGE" uv sync --locked --only-group carla --no-install-project
}

run_probe() {
  local ffmpeg_arguments=()
  if [ -x /opt/argos/ffmpeg/ffmpeg ]; then
    ffmpeg_arguments=(-v /opt/argos/ffmpeg:/ffmpeg:ro)
  fi
  docker run --rm --network argos \
    -v /opt/argos/vision:/app:ro -v argos-venv:/venv:ro -v "$results:/results" "${ffmpeg_arguments[@]}" \
    -e PYTHONPATH=/app/src -e PYTHONDONTWRITEBYTECODE=1 -w /app \
    "$RUNNER_IMAGE" /venv/bin/python -m argos.evaluation.probe.run --test "$1" --host carla --output /results \
    ${ffmpeg_arguments:+--ffmpeg /ffmpeg/ffmpeg}
}

record_environment() {
  cat >"$results/environment.json" <<EOF
{
  "machine_image_id": "$ARGOS_IMAGE_ID",
  "bundle_sha256": "$ARGOS_BUNDLE_SHA256",
  "carla_image": "$CARLA_IMAGE",
  "runner_image": "$RUNNER_IMAGE",
  "gpu": "$(nvidia-smi --query-gpu=name,driver_version --format=csv,noheader | head -1)",
  "docker": "$(docker --version)",
  "image_pull_seconds": $pull_seconds
}
EOF
}

if [ "$ARGOS_RUN" != "none" ]; then
  (prepare) >"$logs/prepare.log" 2>&1
  prepared=$?
  if [ "$prepared" -eq 0 ]; then
    pull_seconds=$(cat /run/argos/pull-seconds)
    record_environment
    for test in ${ARGOS_RUN//,/ }; do
      run_probe "$test" >"$logs/$test.log" 2>&1 || status=failed
      publish "$results" results
    done
  else
    status=failed
  fi
  docker logs carla >"$logs/carla.log" 2>&1
  docker rm -f carla
fi

publish "$logs" logs
printf '{"status":"%s","run":"%s","finished_at":"%s"}\n' "$status" "$ARGOS_RUN" "$(date -u +%FT%TZ)" >"$results/done.json"
publish "$results" results
