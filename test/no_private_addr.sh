# Test: no tracked file holds a private (RFC 1918) IPv4 address (#44).
# Run: bash -euo pipefail test/no_private_addr.sh
# The repository is public. Test network addresses come from the environment.
cd "$(dirname "$0")/.."

o='[0-9]{1,3}'
pat="(^|[^0-9.])(10[.]$o[.]$o[.]$o|192[.]168[.]$o[.]$o|172[.](1[6-9]|2[0-9]|3[01])[.]$o[.]$o)([^0-9]|$)"

hits="$(git ls-files -z | xargs -0 grep -IlE "$pat" -- 2>/dev/null || true)"
if [ -n "$hits" ]; then
  echo "FAIL private address in tracked files (addresses not printed):"
  echo "$hits"
  exit 1
fi
echo "ok   no private address in tracked files"
