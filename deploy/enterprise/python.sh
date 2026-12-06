# Resolve a Python 3 interpreter without relying on an unconfigured pyenv shim.
if command -v py >/dev/null 2>&1 && py -3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
  python_cmd=(py -3)
elif command -v python3 >/dev/null 2>&1 && python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' >/dev/null 2>&1; then
  python_cmd=(python3)
else
  echo 'Python 3.9+ is required. On Windows configure the py launcher, or run in Cloud Shell.' >&2
  exit 1
fi
