# Debian packaging — jiji multi-scope block patches

Two patches that add the multi-scope "block" ergonomics to the **running** Debian
package (`hamster-time-tracker 3.0.3-3`, the `org.gnome.Hamster` D-Bus service in
`/usr/lib/python3/dist-packages/hamster/`). They mirror the fork commits and are derived
to apply over the Debian source so an `apt` install actually picks them up.

Source of truth is the fork (`jiji-wm/jiji-hamster`); these `.patch` files are the
Debian-vehicle projection of two of its commits.

## The patches

| Patch | Fork commit | Touches |
|-------|-------------|---------|
| `patches/same-day-continued-marker-injection.patch` | `feat: auto-mark cloned facts continued within the same day` | `src/hamster/edit_activity.py`, new `src/hamster/lib/blocks.py` |
| `patches/report-per-block-span-active.patch` | `feat(report): add per-block span/active breakdown to the HTML report` | `data/report_template.html` |

Both apply cleanly on **`v3.0.3` + Debian's 5 existing quilt patches** (verified: full
series pops/pushes clean; the de-vendored local-jQuery paths survive patch 2).

## Notes confirming the investigation

- **No plugin hook exists.** hamster 3.0.3 has no `plugins/` directory and no general
  plugin API; the only extension surface is `src/hamster/external.py` (external *activity
  sources*), which can host neither GUI-copy behaviour nor report rendering. Both changes
  are therefore source patches, not plugins.
- **Patch 2 needs no Python change.** `Fact.as_dict()` already serializes per-fact
  `start_time` / `end_time` / raw `description` / `date` into the report's embedded `facts`
  array, so the per-block decode + render runs entirely client-side. The report **grand
  total is untouched** (it stays `sum(fact.delta)`); the block view is presentation-only.
- **Debian jQuery de-vendoring is accounted for.** `Use-jquery-and-jquery-ui-from-local-
  system.patch` rewrites only the `<script src=...>` CDN lines. Patch 2's block-decode
  `<script>` is self-contained (no jQuery) and added at the head/body, away from those
  lines, so it applies cleanly on the de-vendored template and the de-vendoring is
  preserved.
- **Same surface as the user's custom report.** The interactive override template
  (`~/.local/share/hamster/report_template.html`, symlinked into the work2 repo) carries
  the same block view (a filter-aware variant). This bundled-template patch is for fresh
  machines / users without the override.

## Quick path — `build-deb.sh`

The reproducible part (fetch source → apply our patches → bump changelog → build)
is automated:

```sh
packaging/debian/build-deb.sh                # builds the .deb under ~/devel/hamster-debian
packaging/debian/build-deb.sh --install      # also runs the human-gated install (sudo)
packaging/debian/build-deb.sh ~/some/workdir # custom build dir
```

Without `--install` it stops after building and prints the `sudo dpkg -i` / `apt-mark
hold` / service-restart commands. It runs `sudo apt-get build-dep` only if build-deps
are missing. Re-running is idempotent (reuses the extracted tree). The manual steps it
encodes are below.

## Runbook (manual equivalent — human-gated build + install)

The build/install/hold step modifies the system, so run it yourself:

```sh
# 1. Get the Debian source (outside this repo, e.g. ~/devel)
mkdir -p ~/devel/hamster-debian && cd ~/devel/hamster-debian
apt-get source hamster-time-tracker          # pulls 3.0.3-3 (deb-src must be enabled)
cd hamster-time-tracker-3.0.3

# 2. Drop in the two patches and register them in the series
cp <jiji-hamster>/packaging/debian/patches/*.patch debian/patches/
printf '%s\n' \
  same-day-continued-marker-injection.patch \
  report-per-block-span-active.patch >> debian/patches/series
quilt push -a                                 # confirm both apply clean

# 3. Bump the version + changelog (local suffix)
DEBEMAIL="you@example.com" DEBFULLNAME="Your Name" \
  dch -v 3.0.3-3+jiji1 --distribution UNRELEASED "jiji multi-scope block patches"

# 4. Build (needs build-deps: dh-python, itstool, ...)
sudo apt-get build-dep hamster-time-tracker
dpkg-buildpackage -b -uc -us

# 5. Install the rebuilt package and pin it so apt won't clobber it
sudo dpkg -i ../hamster-time-tracker_3.0.3-3+jiji1_all.deb
sudo apt-mark hold hamster-time-tracker

# 6. Restart the D-Bus service (or log out/in) so the running service reloads
pkill -f hamster-service || true
```

A pre-bumped `debian/changelog` and the applied series already exist in the throwaway tree
at `~/devel/hamster-debian/hamster-time-tracker-3.0.3` from the derivation session; steps
2–3 there are already done if that tree is still present.

### Fallback (waf, no Debian package)

If quilt/`dpkg-buildpackage` is impractical, build the fork directly per the workspace
install regime (`scripts/build.sh jiji-hamster` then `sudo ./waf install`). This installs
system-wide and you must ensure the `org.gnome.Hamster` D-Bus service resolves to the
waf-installed tree — hence it stays human-gated.
