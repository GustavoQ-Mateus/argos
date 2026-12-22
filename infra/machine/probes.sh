#!/bin/bash
# Sourced by run.sh. A probe that runs past its limit is stopped and the next one runs.

PROBE_LIMIT_DEFAULT_MINUTES=12
PROBE_LIMIT_T02_MINUTES=20
PROBE_LIMIT_T01_MINUTES=25
PROBE_KILL_AFTER_SECONDS=30
SECONDS_PER_MINUTE=60
EXIT_CODE_TIMEOUT=124
EXIT_CODE_KILLED=137

probe_limit_seconds() {
  if [ -n "${ARGOS_PROBE_LIMIT_SECONDS:-}" ]; then
    echo "$ARGOS_PROBE_LIMIT_SECONDS"
    return
  fi
  case "$1" in
    t01) echo $((PROBE_LIMIT_T01_MINUTES * SECONDS_PER_MINUTE)) ;;
    t02) echo $((PROBE_LIMIT_T02_MINUTES * SECONDS_PER_MINUTE)) ;;
    *) echo $((PROBE_LIMIT_DEFAULT_MINUTES * SECONDS_PER_MINUTE)) ;;
  esac
}

run_probe() {
  local ffmpeg_arguments=()
  if [ -x /opt/argos/ffmpeg/ffmpeg ]; then
    ffmpeg_arguments=(-v /opt/argos/ffmpeg:/ffmpeg:ro)
  fi
  docker rm -f probe >/dev/null 2>&1
  timeout --kill-after="$PROBE_KILL_AFTER_SECONDS" "$(probe_limit_seconds "$1")" docker run --name probe --network argos \
    -v /opt/argos/vision:/app:ro -v argos-venv:/venv:ro -v "$results:/results" "${ffmpeg_arguments[@]}" \
    -e PYTHONPATH=/app/src -e PYTHONDONTWRITEBYTECODE=1 -w /app \
    "$RUNNER_IMAGE" /venv/bin/python -u -m argos.evaluation.probe.run --test "$1" --host carla --output /results \
    ${ffmpeg_arguments:+--ffmpeg /ffmpeg/ffmpeg}
  local code=$?
  docker rm -f probe >/dev/null 2>&1
  if [ "$code" -eq "$EXIT_CODE_TIMEOUT" ] || [ "$code" -eq "$EXIT_CODE_KILLED" ]; then
    echo "probe $1 stopped by its time limit of $(probe_limit_seconds "$1") seconds"
  fi
  return "$code"
}

run_probes() {
  local test
  for test in ${1//,/ }; do
    run_probe "$test" >"$logs/$test.log" 2>&1 || status=failed
    publish "$results" results
    publish "$logs" logs
  done
}
