#!/bin/bash
# Sourced by run.sh after probes.sh. Each item is published as soon as it is ready.

GENERATION_LIMIT_SAMPLES_MINUTES=30
GENERATION_LIMIT_SCENARIO_MINUTES=25
GENERATION_LIMIT_SHOWCASE_MINUTES=40
GENERATION_LIMIT_PAINT_MINUTES=10
EXIT_CODE_REJECTED=2
UPLOAD="${ARGOS_UPLOAD:-/usr/local/sbin/argos-upload}"

is_probe() {
  case "$1" in
    smoke | t0[1-6]) return 0 ;;
    *) return 1 ;;
  esac
}

needs_ffmpeg() {
  local item
  for item in ${1//,/ }; do
    if [ "$item" = "t01" ] || { [ "$item" != "none" ] && ! is_probe "$item"; }; then
      return 0
    fi
  done
  return 1
}

generation_limit_seconds() {
  if [ -n "${ARGOS_PROBE_LIMIT_SECONDS:-}" ]; then
    echo "$ARGOS_PROBE_LIMIT_SECONDS"
    return
  fi
  case "$1" in
    samples) echo $((GENERATION_LIMIT_SAMPLES_MINUTES * SECONDS_PER_MINUTE)) ;;
    paint) echo $((GENERATION_LIMIT_PAINT_MINUTES * SECONDS_PER_MINUTE)) ;;
    showcase*) echo $((GENERATION_LIMIT_SHOWCASE_MINUTES * SECONDS_PER_MINUTE)) ;;
    *) echo $((GENERATION_LIMIT_SCENARIO_MINUTES * SECONDS_PER_MINUTE)) ;;
  esac
}

item_folder() {
  case "$1" in
    samples | paint) echo "$1" ;;
    *) echo "scenarios/$1" ;;
  esac
}

generate_item() {
  docker rm -f generator >/dev/null 2>&1
  timeout --kill-after="$PROBE_KILL_AFTER_SECONDS" "$(generation_limit_seconds "$1")" docker run --name generator \
    --network argos -v /opt/argos/vision:/app:ro -v argos-venv:/venv:ro -v "$results:/results" \
    -v /opt/argos/ffmpeg:/ffmpeg:ro -e PYTHONPATH=/app/src -e PYTHONDONTWRITEBYTECODE=1 -w /app \
    "$RUNNER_IMAGE" /venv/bin/python -u -m argos.evaluation.generator.run --run "$1" --host carla \
    --definitions /app/scenarios --output /results --ffmpeg /ffmpeg/ffmpeg
  local code=$?
  docker rm -f generator >/dev/null 2>&1
  if [ "$code" -eq "$EXIT_CODE_TIMEOUT" ] || [ "$code" -eq "$EXIT_CODE_KILLED" ]; then
    echo "item $1 stopped by its time limit of $(generation_limit_seconds "$1") seconds"
  fi
  return "$code"
}

# The report is sent last, and only if everything else arrived: it is what says a scenario is done.
publish_item() {
  local folder="$results/$1" failed=0 file
  [ -d "$folder" ] || return 0
  while read -r file; do
    "$UPLOAD" "$folder/$file" "results/$1/$file" || {
      echo "upload failed: results/$1/$file"
      failed=1
    }
  done < <(find "$folder" -type f ! -name report.json ! -name '*.part' -printf '%P\n')
  if [ "$failed" -eq 0 ] && [ -f "$folder/report.json" ]; then
    "$UPLOAD" "$folder/report.json" "results/$1/report.json" || failed=1
  fi
  return "$failed"
}

run_items() {
  local item
  for item in ${1//,/ }; do
    if is_probe "$item"; then
      run_probes "$item"
      continue
    fi
    local started=$SECONDS
    local code=0
    generate_item "$item" >"$logs/$item.log" 2>&1 || code=$?
    if [ "$code" -ne 0 ]; then
      status=failed
    fi
    if [ "$code" -ne 0 ] && [ "$code" -ne "$EXIT_CODE_REJECTED" ]; then
      docker restart carla >>"$logs/$item.log" 2>&1
    fi
    echo "item $item ran for $((SECONDS - started)) seconds" >>"$logs/$item.log"
    publish_item "$(item_folder "$item")" >>"$logs/$item.log" 2>&1 || status=failed
    echo "item $item ran and was published in $((SECONDS - started)) seconds" >>"$logs/$item.log"
    publish "$logs" logs
  done
}
