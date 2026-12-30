#!/usr/bin/env bash
# Runs the sniper every INTERVAL_MIN minutes inside one Actions job, because
# GitHub throttles the */10 cron to roughly one run per 4–6 hours.
# Stops cleanly after LOOP_MIN minutes so the state cache is saved at job end. LOOP_MIN=0 is a single pass.
set -u
INTERVAL_MIN="${INTERVAL_MIN:-10}"
LOOP_MIN="${LOOP_MIN:-300}"
start=$(date +%s)
deadline=$((start + LOOP_MIN * 60))
i=0
git config user.name "grail-hunter-bot"
git config merge.finds.driver "python ops/merge_finds.py %O %A %B"   # keep finds of parallel jobs
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
while :; do
  i=$((i + 1))
  echo "::group::Scan $i ($(date -u +%H:%M) UTC)"
  python sniper.py run || echo "scan $i failed (continuing)"
  python sulle.py run || echo "sulle $i failed (continuing)"
  python risk.py report || true
  git add -A data/ $(ls FINDS.md SULLE.md 2>/dev/null)
  if ! git diff --cached --quiet; then
    git commit -q -m "Löydöt päivitetty [skip ci]"
    for t in 1 2 3; do
      git pull -q --rebase -X theirs origin "${GITHUB_REF_NAME}" && git push -q && break
      sleep $((t * 5))
    done
  fi
  echo "::endgroup::"
  next=$((start + i * INTERVAL_MIN * 60))
  [ "$next" -ge "$deadline" ] && break
  if [ "$(gh api "repos/${GITHUB_REPOSITORY}" --jq .private 2>/dev/null)" = "true" ]; then
    echo "The repo is private now: stop looping, runner minutes are limited"; break
  fi
  now=$(date +%s)
  [ "$next" -gt "$now" ] && sleep $((next - now))
done
echo "Done: $i scans in $(( ($(date +%s) - start) / 60 )) min"
