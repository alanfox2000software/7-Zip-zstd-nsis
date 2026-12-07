# Reusable NSIS and Windows icon overlay

This folder preserves the customizations of
[alanfox2000software/7-Zip-zstd-nsis](https://github.com/alanfox2000software/7-Zip-zstd-nsis)
independently of the upstream release, so they can be reapplied without hunting
through old commits or downloading replacement artwork again.

## Upstream sync record

- Source: <https://github.com/mcmilk/7-Zip-zstd>
- Release tag: [`v26.05-v1.5.7-R1`](https://github.com/mcmilk/7-Zip-zstd/tree/v26.05-v1.5.7-R1)
- Revision: `07f03a46ef7642bf9ace70070d8874d2b92b4e70`
- Upstream commit: `version bump (release v26.05-v1.5.7-R1)`, 2 November 2026
- Version at this revision: **26.05 ZS v1.5.7 R1**
- Sync performed: 7 December 2026
- Resource snapshot: fork commit `5bcff0268a9d1da3f27b15afa813a709a31fa14d`

The source tree is pinned to this exact release tag, not upstream `master`.
The earlier 26.06/master sync remains in Git history, but its newer code and build
changes were removed from the working source in a follow-up commit without
rewriting branch history. Relative to the selected tag, the only source/resource
changes are the NSIS switch and this fork's existing icon artwork; the remaining
additions are this patch package, its CI workflow and repository metadata/docs.
Upstream icon license notices were retained.

## Contents

| Customization | Original fork commit | Reusable content |
| --- | --- | --- |
| Enable NSIS script extraction | `e8e2a3dd4` | `0001-enable-nsis-script-extraction.patch` |
| Windows 11-style archive icons | `247f51593` | 36 archive ICO files in `resources/CPP/7zip/Archive/Icons/` |
| High-definition application artwork | `7ef274366` | 6 installer, uninstaller, File Manager, GUI and Explorer resources |
| Cabinet self-extractor icon | `5225085ab` | 4 identical cabinet ICO files for the C setup and C++ SFX modules |

`resources/` mirrors destination paths from the source-tree root. `manifest.json`
records every destination, group and SHA-256 checksum. There are **46 binary
resources: 45 ICO files and one BMP**. Application/shell/SFX ICO files include
16x16 and 256x256 images; the About-dialog `7zipLogo.ico` is intentionally
rectangular (112x64). The Explorer menu bitmap retains its original dimensions.
No resource IDs, associations or `.rc` paths are changed.

`apm.ico` and `sfs.ico` are fork-only additions, marked `"create": true` in the
manifest. All other destination files must already exist in the upstream tree.

Enabling `NSIS_SCRIPT` makes the NSIS handler expose a decompiled **`[NSIS].nsi`**
entry alongside the installer payload. This is reconstructed script, not a
byte-for-byte recovery of the author's original source. As noted in the source,
it increases the size of builds that include the NSIS handler. Minimal `7za` or
`7zr` builds do not acquire NSIS support just by enabling this switch.

## Apply to a future upstream release

Requirements: **Python 3.8+**, no third-party modules. Git is only needed for the
optional manual source-patch route and reviewing a Git checkout.

1. Start with a clean upstream checkout or unpacked upstream source release.
   Keep this complete `patch/` folder from the fork, either inside that tree or
   separately. Make a commit/backup first: the tool intentionally replaces the
   resource files listed in the manifest.
2. Preview the changes, then apply and verify (run these from this fork's root):

   ```sh
   python3 patch/apply.py /path/to/new-7-Zip-zstd --dry-run
   python3 patch/apply.py /path/to/new-7-Zip-zstd
   python3 patch/apply.py /path/to/new-7-Zip-zstd --check
   ```

   On Windows use `py -3` instead of `python3` and quote paths containing spaces.
   If `patch/` is inside the target source tree, omit the target argument:

   ```sh
   python3 patch/apply.py --dry-run
   python3 patch/apply.py
   python3 patch/apply.py --check
   ```

3. Review the source/resource diff and build using the upstream build workflow.
   The upstream tree need not be the recorded revision, but changed layouts or
   NSIS implementation changes require manual review. The tool checks **all**
   inputs before writing, preserves LF/CRLF line endings in the NSIS header,
   verifies packaged checksums, and refuses missing/renamed destinations (except
   the two explicitly declared additions) or an ambiguous NSIS macro. It does
   not merge source conflicts or stage files for you. Filesystem write failures
   are not transactional; restore your backup/commit if an apply is interrupted.
4. Run it again if desired: a second apply changes zero files. `--dry-run` never
   writes. `--check` never writes and exits 1 for unapplied changes, 2 for invalid
   input/layout, or 0 when everything matches. Dry-run/apply exit 2 for invalid
   input/layout as well.

For a Git **merge** update, retain this folder, resolve any upstream source
conflicts, and run the same apply/check commands before completing the merge.
Review changed `.rc` files and resource paths rather than discarding upstream
changes wholesale. If Git reports binary conflicts, explicitly stage the
resolved resource files after applying the overlay.

### Manual application

The `.patch` file contains only the source change; binary resources are stored
as normal files rather than opaque Git binary patch hunks. From the new upstream
source root:

```sh
git apply --check /path/to/this/patch/0001-enable-nsis-script-extraction.patch
git apply /path/to/this/patch/0001-enable-nsis-script-extraction.patch
```

Then copy the contents of `resources/` over the same relative paths in the source
root (including all subdirectories), or use `apply.py`, which safely handles an
already-enabled NSIS macro and installs the resources too. Do not apply the text
patch twice. Prefer the helper when upstream line numbers/context have shifted.

## Validation

Portable checks (also run by `.github/workflows/customizations.yml`):

```sh
python3 patch/apply.py --check
python3 -m unittest discover -s patch/tests -v
```

The tests cover hashes and ICO directory bounds/sizes, matching live resources,
first/repeated application, read-only checks/dry-runs, CRLF preservation,
fork-only additions, corrupt resources, missing destinations, path traversal,
and incompatible NSIS macro layouts.

Runtime NSIS regression (requires a native C++ toolchain and NSIS `makensis`):

```sh
make -C CPP/7zip/Bundles/Alone2 -f makefile.gcc -j2 IS_X64=1 USE_ASM=
mkdir -p build
makensis -DOUTPUT="$PWD/build/nsis-zlib.exe" patch/tests/fixture.nsi
makensis -DSOLID -DOUTPUT="$PWD/build/nsis-solid.exe" patch/tests/fixture.nsi
python3 patch/tests/check_nsis.py CPP/7zip/Bundles/Alone2/_o/7zz build/nsis-zlib.exe
python3 patch/tests/check_nsis.py CPP/7zip/Bundles/Alone2/_o/7zz build/nsis-solid.exe
```

These commands are for Linux x86-64; use the appropriate upstream build command
and full-featured binary on other platforms. Leave `USE_ASM` **empty**, not `0`:
the makefiles test whether it is defined. The fixtures cover non-solid Deflate
and solid LZMA, verify the `[NSIS].nsi` contents, and compare the extracted payload.
**The generated installer EXEs are never executed.** CI compiles the fixtures
from source instead of downloading or committing executable samples.

Validated for this sync: GCC full standalone build; both runtime fixtures
(compiled locally with NSIS 3.13); overlay on a fresh archive of the recorded
upstream revision reproduces all 47 source/resource changes; repeated apply is
a no-op. Windows GUI builds and visual checks still need a Windows environment;
structural icon checks are not a substitute for reviewing them in Explorer.

## Maintaining the package

- When intentionally changing artwork, update **both** the live resource and its
  corresponding file under `resources/`, then update its manifest SHA-256.
- For added/renamed upstream formats, review resource IDs and paths, add the
  artwork and manifest entry, and adjust the tests' expected counts if needed.
- When rebasing the source change, regenerate the NSIS `.patch` against a clean
  upstream tree, update the manifest/recorded revision here, then run the checks
  and runtime fixtures again.
- Do not include build outputs, downloaded tools or generated installer fixtures
  in this package.

## Resource provenance and licenses

The binary artwork is preserved **unchanged from this fork's existing commits**
listed above; no Windows system DLLs or new third-party artwork were downloaded
for this overlay. The history does not separately identify the original author
or license of each replacement icon; this package does not assert a new license
or relicense those files. Confirm any artwork redistribution rights separately.
Retain the repository's existing copyright/license notices and
`CPP/7zip/Archive/Icons/README`, which contains the upstream Fluent icon notice.
That upstream notice should not be assumed to grant rights to every replacement
resource in this fork. Source licensing remains as documented in `COPYING` and
upstream source headers.
