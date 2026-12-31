# Ecru's additions

The code Ecru adds to the 1541ultimate firmware. The user-facing description is in
[`.github/README.md`](../../.github/README.md). 1541ultimate files carry only an
`#include` or a one-line hook, so a merge of 1541ultimate master rarely conflicts.
`make -C software/custom/tests` checks that every hook is still in place and runs
the host tests; the workflow runs it on every build.

| Feature | Files here | Hooks in |
|---|---|---|
| Assembly64, CommoServe or custom search server, switched with C=+A on the query form | `assembly_*`, `search_*`, `userif_config.h`, `ids.h` | `network/assembly.*`, `userinterface/` |
| SID player rewind and fast forward; on `u64ii`, the video standard of the tune while it plays | `sid_session_*`, `sid_override.h` (the player is in `6502/sidcrt`) | `io/c64/c64_subsys.cc`, `filetypes/filetype_sid.cc`, `u64/u64_config.cc` |
| Keyboard lighting, and the Rainbow Sparkle, Sparkle and Default case modes | `lights*.h`, `case_layout.h`, `keyboard_layout.h`, `sid_activity.h` | `u64/led_strip.cc` |
| Build-dated firmware name | `firmware_name.*`, `firmware_bitstream.*` | `api/routes.cc`, `userinterface/system_info.cc`, `target/u64ii/riscv/{ultimate,update}/Makefile` |
| The device reports the name C64 Ultimate | `product_name.h` | `system/product.cc`, `filetypes/filetype_u2p.cc` |

When either lighting controller uses SID Music or Auto SID lighting, SID file
autoconfiguration prefers an available UltiSID engine. UltiSID exposes the voice
envelopes that drive reactive lighting. With reactive lighting disabled, SID
playback keeps its usual socket-first autoconfiguration order.

## Nightly releases

`.github/workflows/nightly.yml` runs every day at 03:00 (Europe/London). It
merges new 1541ultimate master commits into `ecru` (`ci/merge_upstream.sh`). If
anything that goes into the firmware differs from the latest release
(`ci/firmware_fingerprint.sh` ignores documentation, tests, CI files and the
U2+L FPGA project), it
builds `u64ii`, pushes the merge to `ecru` and publishes the release
`ecru-<date>` with `ecru-<date>.ue2`. A day without such a change gives no
release. A day has at most one release, by default the one at 03:00; what changes
after it is released the next night. Pull before you commit to the branch.

- `ci/release_notes.sh` summarizes the 1541ultimate and Ecru firmware changes
  since the previous published release. The release links to the installation
  and recovery guides. The build-info asset carries the checksums and provenance.
- The London build date gives System Information, `/v1/info`, and the release
  filename their date, even when publishing happens on a later day. A tag
  suffix such as `-2` only appears when an earlier attempt of that day failed
  and left its tag or a draft behind.
- Installer copies of the FPGA headers also carry the Ecru name and build
  date. System Information labels the inherited version as **Base version**
  so firmware browsers that infer a vendor from **Software version** can
  use the installer label. The FPGA configuration data is copied as-is.
- The branch keeps its own `.github/workflows`; 1541ultimate workflow changes are
  not merged. GitHub does not let the workflow token push them.
- A merge conflict fails the run, which names the files. Merge 1541ultimate master
  by hand, resolve and push.
- Start the workflow by hand to release ahead of the nightly run. Its `release` input releases
  even when the firmware is unchanged, for example after a change to the release files.
  Neither gives a second release on a day that has one.
- GitHub runs the schedule only while `ecru` is the default branch.
- `.github/workflows/pages.yml` publishes `.github/site` and `.github/assets` to
  GitHub Pages when either changes on `ecru`.

## MultiCore

[TRX64U-MultiCore](https://github.com/Jondalar/TRX64U-MultiCore) starts other
firmware from the SD card and leaves the flash as it is. Each release carries
`ecru.cor` (XC7A50T) and `ecru_100T.cor` (XC7A100T), which
`ci/multicore_cor.py` packs from the `.cfw`: the FPGA bitstream and the
application, both unchanged. Their SHA-256 sums are in the build-info asset and
in `SHA256SUMS`. If packing fails, the run shows a warning and the release comes
out without these files.

The job `registry` then calls the
[MultiCore core registry](https://github.com/trx64-mc/registry#publish-a-core),
which opens a pull request for the entry `cores/ecru.toml`. MultiCore installs
and updates Ecru from that entry with **F5**. The registry holds the link, size,
SHA-256 and version, not the files. The version is the date without leading
zeros, `<year>.<month>.<day>`: `ecru-20270105` is `2027.1.5`.

### Registry setup, once

Without the two secrets the job is skipped with a notice.

1. Create a signing key without a passphrase:
   `ssh-keygen -t ed25519 -N "" -C "chrisgleissner trx64 registry signing" -f registry_key`
2. Create a classic personal access token with the scopes `public_repo` and
   `workflow` (GitHub: Settings, Developer settings, Personal access tokens,
   Tokens (classic)). It must belong to `chrisgleissner`. The registry pushes
   the entry to a fork of itself in that account. When the token expires, renew
   the secret.
3. Store both in this repository:
   `gh secret set REGISTRY_SSH_KEY -R chrisgleissner/ecru < registry_key` and
   `gh secret set REGISTRY_TOKEN -R chrisgleissner/ecru`, which asks for the token.
4. Open a pull request on `trx64-mc/registry` that appends this to
   `maintainers.toml`, with the line from `registry_key.pub` as `key`:

   ```toml
   [[maintainer]]
   login = "chrisgleissner"
   key = "ssh-ed25519 AAAA... chrisgleissner trx64 registry signing"
   ```

Once the registry's team has merged it, signed entries merge by themselves. The
first one claims the id `ecru`. To enter a release before the next firmware
change, run the nightly workflow with its `release` input.

## Tests

`tests/e2e/io/c64/sid_seek_test.py` checks seeking on a device. It is not part of
`run-tests`; its packages are in `tests/requirements-custom.txt`.

## Limits

- The firmware cannot tell a C64 Ultimate from an Ultimate 64 Elite II, so every
  `ue2` build drives the C64 Ultimate's case and keyboard LEDs. On an Elite II the
  upstream LED strip settings (type and length) are not offered. It also reports
  the name C64 Ultimate.
- A U64 setting saved while a tune plays also saves the tune's video standard and
  the turbo register setting.
