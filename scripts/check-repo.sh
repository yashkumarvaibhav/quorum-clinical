#!/usr/bin/env bash
# Fails when something is committed that must not be public: keys, env files, private keys, attribution lines in new commits.
# Usage: scripts/check-repo.sh   (whole tree and whole history)
set -uo pipefail
cd "$(git rev-parse --show-toplevel)"
bad=0
fail() { echo "✗ $1"; sed 's/^/    /' <<<"$2" | cut -c1-160 | head -10; bad=1; }

files=$(git log --all --name-only --format= | sort -u | grep -E '(^|/)\.env($|\.)|\.(pem|key|p12|pfx)$|(^|/)id_(rsa|ed25519)$' | grep -v '\.env\.example$' || true)
[ -z "$files" ] || fail "secret files in the history" "$files"

keys='sk-(proj-|ant-|or-)?[A-Za-z0-9_-]{20,}|gsk_[A-Za-z0-9]{20,}|AIza[A-Za-z0-9_-]{30,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|AKIA[A-Z0-9]{16}|sb_secret_[A-Za-z0-9_-]{20,}|sbp_[a-f0-9]{30,}|xox[abp]-[A-Za-z0-9-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|postgres(ql)?://[^:@/ ]+:[^@/ $<{]{6,}@[A-Za-z][A-Za-z0-9-]*\.[A-Za-z0-9]'
# Database links to localhost or a container name are fine. Only file names and commits are printed, never the value.
hits=$(git grep -lIE -e "$keys" -- . ':!scripts/check-repo.sh' || true)
[ -z "$hits" ] || fail "looks like a key in these files" "$hits"
old=$(git log --all --format='%h %s' -G"$keys" --extended-regexp -- . ':!scripts/check-repo.sh' || true)
[ -z "$old" ] || fail "looks like a key in these commits" "$old"

credit=$(git log --all --format='%h %B' | grep -iE '^(.{0,45} )?(co-authored-by:|.*generated with \[?(claude|codex|cursor|gemini))' || true)
[ -z "$credit" ] || fail "attribution lines in commits" "$credit"

[ $bad = 0 ] && echo "✓ no secrets or attribution lines found"
exit $bad
