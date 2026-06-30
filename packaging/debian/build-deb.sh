#!/usr/bin/env bash
# Build a local Debian package of hamster-time-tracker with the jiji block
# patches applied. Automates the reproducible part of packaging/debian/README.md:
#   apt-get source -> apply our quilt patches -> bump changelog -> dpkg-buildpackage
# It STOPS before installing: swapping the running D-Bus service is human-gated, so
# the final `sudo dpkg -i` / `apt-mark hold` / service restart are only printed.
#
# Usage:
#   packaging/debian/build-deb.sh [WORKDIR]      # build the .deb (default WORKDIR=~/devel/hamster-debian)
#   packaging/debian/build-deb.sh --install [WORKDIR]   # also run the human-gated install (sudo) at the end
#
# Re-running is safe/idempotent: an existing extracted tree is reused, patches and
# the changelog entry are only added once.
set -euo pipefail

DO_INSTALL=0
if [ "${1:-}" = "--install" ]; then DO_INSTALL=1; shift; fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"   # .../packaging/debian
PATCH_SRC="$SCRIPT_DIR/patches"
WORKDIR="${1:-$HOME/devel/hamster-debian}"
PKG="hamster-time-tracker"
LOCAL_VER_SUFFIX="+jiji1"
OUR_PATCHES="same-day-continued-marker-injection.patch report-per-block-span-active.patch"

command -v dpkg-buildpackage >/dev/null || { echo "error: dpkg-dev not installed (apt-get install dpkg-dev quilt devscripts)"; exit 1; }
[ -d "$PATCH_SRC" ] || { echo "error: patch source dir not found: $PATCH_SRC"; exit 1; }

mkdir -p "$WORKDIR"; cd "$WORKDIR"

# 1. Fetch + extract the Debian source once.
SRCDIR="$(find . -maxdepth 1 -type d -name "${PKG}-*" | head -1)"
if [ -z "$SRCDIR" ]; then
    echo "==> apt-get source $PKG (deb-src must be enabled)"
    apt-get source "$PKG"
    SRCDIR="$(find . -maxdepth 1 -type d -name "${PKG}-*" | head -1)"
fi
[ -n "$SRCDIR" ] || { echo "error: could not obtain $PKG source"; exit 1; }
cd "$SRCDIR"
echo "==> source tree: $WORKDIR/$SRCDIR"

# 2. Drop in our patches and register them in the series (idempotent).
cp "$PATCH_SRC"/*.patch debian/patches/
for p in $OUR_PATCHES; do
    grep -qxF "$p" debian/patches/series || echo "$p" >> debian/patches/series
done

# 3. Apply the full series (no-op if already applied), then VERIFY ours landed.
# `quilt push -a` exits non-zero when the series is already fully applied, so we
# can't trust its exit code alone — assert each of our patches is actually applied
# rather than masking a real conflict and building an unpatched package.
export QUILT_PATCHES=debian/patches
quilt push -a >/dev/null 2>&1 || true
for p in $OUR_PATCHES; do
    quilt applied | grep -qxF "$p" || {
        echo "error: $p failed to apply (conflict?). Run 'quilt push -a' in $PWD to inspect." >&2
        exit 1
    }
done
echo "==> patches applied; top: $(quilt applied | tail -1)"

# 4. Bump the changelog once.
CUR_VER="$(dpkg-parsechangelog -S Version)"
if [[ "$CUR_VER" != *"$LOCAL_VER_SUFFIX"* ]]; then
    echo "==> dch: ${CUR_VER}${LOCAL_VER_SUFFIX}"
    DEBEMAIL="${DEBEMAIL:-$USER@$(hostname -f 2>/dev/null || hostname)}" \
    DEBFULLNAME="${DEBFULLNAME:-$(git config user.name 2>/dev/null || echo "$USER")}" \
        dch -v "${CUR_VER}${LOCAL_VER_SUFFIX}" --distribution UNRELEASED \
            "jiji multi-scope block patches (same-day .. injection; per-block report view)"
else
    echo "==> changelog already at $CUR_VER"
fi

# 5. Ensure build-deps, then build.
if ! dpkg-checkbuilddeps 2>/dev/null; then
    echo "==> installing build-deps (sudo)"
    sudo apt-get build-dep -y "$PKG"
fi
echo "==> dpkg-buildpackage -b -uc -us"
dpkg-buildpackage -b -uc -us

DEB="$(ls -t "$WORKDIR"/${PKG}_*"${LOCAL_VER_SUFFIX}"_*.deb 2>/dev/null | head -1)"
echo
echo "============================================================"
echo "Built: ${DEB:-<not found>}"
echo "============================================================"

if [ "$DO_INSTALL" = "1" ] && [ -n "${DEB:-}" ]; then
    echo "==> installing (sudo) + holding + restarting service"
    sudo dpkg -i "$DEB"
    sudo apt-mark hold "$PKG"
    pkill -f hamster-service 2>/dev/null || true
    echo "Installed and held. The org.gnome.Hamster service will respawn patched."
else
    cat <<EOF
Human-gated install (run when ready to swap the running service):
  sudo dpkg -i "${DEB:-<deb>}"
  sudo apt-mark hold $PKG          # stop apt upgrades from clobbering it
  pkill -f hamster-service         # respawn the D-Bus service patched
Revert:
  sudo apt-mark unhold $PKG && sudo apt-get install --reinstall $PKG
EOF
fi
