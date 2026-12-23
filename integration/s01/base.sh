set -euo pipefail
pub=94ffa910dc5541d8f0d71ea9169827e9f49868cb
build=3c06d2f7cbd06f8dab0e361cdaf6c2622c7f09f0
tag=darkwolf-fluid-fire-f061-clean-production-20261223
git merge-base --is-ancestor "$pub" HEAD
git diff --exit-code "$pub" HEAD -- . ':!integration/s01/**' ':!.github/workflows/DW_S01.yml'
gh api "repos/$GITHUB_REPOSITORY/actions/runs/51286639437" | jq -e --arg sha "$pub" '.conclusion=="success" and .head_sha==$sha'
test "$(git rev-parse "$tag^{commit}")" = "$build"
git merge-base --is-ancestor "$build" "$pub"
mkdir incoming source
gh release download "$tag" -D incoming
(cd incoming && sha256sum -c <<'SUMS'
99bc77825fcddaf9067c1445f3d7364a387c9e5303f7e0ea0b1c7bb80a579e90  SHA256SUMS.txt
0b8461dc37e1c49ed493cc70df9c72a9b817ca545af1fb089620a55feb42d501  DarkWolf_Rend2_Fluid_Fire_F06.1_Clean_Production_Win64.zip
5e8f1f62a2bdf47a05eee4818fe7d11f19bc9f3bfd11fd9e8d47e15fd6e99f1a  DarkWolf_Rend2_Fluid_Fire_F06.1_Clean_Production_Exact_Source.tar.gz
SUMS
sha256sum -c SHA256SUMS.txt
jq 'keys,.promotion_run,.promotion_commit' PRODUCTION_MANIFEST.json
unzip -Z1 *Win64.zip)
tar xzf incoming/*tar.gz -C source --strip-components=1
(cd source && sha256sum --quiet -c SOURCE_SHA256SUMS.txt)
