#!/bin/sh
# Make SHELL wrapper that times every recipe line:  make build SHELL=scripts/tools/timed-shell.sh
# Appends "start" and "done" rows (epoch seconds, status, command) to $BUILD_TIMING_LOG
# (default output/build-timing.tsv), so a long build can be watched with `tail -f` and ranked afterwards.
log=${BUILD_TIMING_LOG:-output/build-timing.tsv}
shift  # make passes: -c '<command>'
start=$(date +%s)
printf 'start\t%s\t\t\t%s\n' "$start" "$1" >> "$log"
/bin/sh -c "$1"
status=$?
end=$(date +%s)
printf 'done\t%s\t%s\t%s\t%s\n' "$end" "$((end - start))" "$status" "$1" >> "$log"
exit $status
