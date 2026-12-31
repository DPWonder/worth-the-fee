#!/bin/zsh
# The owner's logs and numbers live in a second, private repository that shares this folder.
# Same file paths as before; the public repository ignores them.
cd "$(dirname "$0")"
G=(git --git-dir=.private.git --work-tree=.)
[ -d .private.git ] || { echo "No private repository here; skipped."; exit 0; }
setopt null_glob
"${G[@]}" add -f RESUME.md private-sync.sh outreach posts \
  research/owner-log.md research/numbers.csv research/compounding.csv research/bing*.csv research/rakuten-referrals.csv \
  research/daily-*.md research/tune-up-*.md research/join-pages-*.md research/private \
  outside-review .claude/launch.json links.paused.json 2>/dev/null   # these three stood in no copy until 2026-12-31 (found by a test restore)
"${G[@]}" commit -q -m "${1:-Logs $(date +%F\ %H:%M)}" || { echo "Private logs: nothing new."; exit 0; }
"${G[@]}" push -q origin main && echo "Private logs saved."
