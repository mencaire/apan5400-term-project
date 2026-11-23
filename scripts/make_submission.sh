#!/usr/bin/env bash
# Build the final submission (due Dec 14) in submission/:
#   - nyc-stay-lens-<commit>.zip : the full repository at the current commit
#   - 01_extract.ipynb ... 05_evidence.ipynb : the notebooks, uploaded separately
# The lecturer asked for "the notebooks plus a zip of the full repository" (Nov 23).
#
# The zip comes from `git archive`, so it holds exactly the committed files: data/, .env,
# .venv/ and web/node_modules/ can't end up in it. The notebooks are copied from your
# working copy, because git stores them without outputs (nbstripout): run them first so
# the graders see results. Usage: make submission
set -euo pipefail

cd "$(git rev-parse --show-toplevel)"
out="submission"
name="nyc-stay-lens-$(git rev-parse --short HEAD)"

dirty=$(git status --porcelain --untracked-files=no -- . ':(exclude)notebooks/*.ipynb')
if [ -n "$dirty" ]; then
  echo "Uncommitted changes outside notebooks/ (the zip only has committed files):"
  echo "$dirty"
  echo "Commit them first, or press Enter to build from the last commit anyway."
  read -r _
fi

rm -rf "$out"
mkdir -p "$out"
git archive --format=zip --prefix="$name/" -o "$out/$name.zip" HEAD
cp notebooks/*.ipynb "$out/"

missing=0
for nb in "$out"/*.ipynb; do
  if ! grep -q '"output_type"' "$nb"; then
    echo "WARNING: $(basename "$nb") has no outputs; run it before submitting."
    missing=1
  fi
done

echo
echo "Built $out/:"
ls -lh "$out"
[ "$missing" -eq 0 ] || echo "Some notebooks have no outputs (see warnings above)."
