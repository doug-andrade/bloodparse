# Releasing

How bloodparse gets to the people who install it, and what each step needs. Publishing is Doug's decision each time: a
version that is out on npm or PyPI can't be replaced, only followed by a higher one.

## Check the accuracy
The other checks compare with LiteParse and with saved results, so they don't see a fault that both have, or one on a kind of page that
none of them has. This one asks if the output is what a person sees on the page. Do it on the commit to be released, before
the version is set, with the program of the last release beside its `libpdfium.so` or `libpdfium.dylib` as `OLD`:

1. **Facts, one second.** `scripts/check_pages.py --against OLD pages FOLDER...` names each thing that the last release read
   rightly and this one doesn't.
2. **What changed, about a minute for 25,000 pages.** `scripts/judge_pages.py changed OLD ./bp OUT FILE...` finds the pages that read
   otherwise than before, and picks 40 of them: 20 with the clearest signs of a fault, and 20 at random. Judge them by eye,
   without looking up which output is the new one, then run `scripts/judge_pages.py add OUT`.
3. **New pages.** Draw about 50 pages at random from documents that nobody has used yet, and make a [set](../scripts/judge_pages.py)
   of them: a folder with the files and `pages.tsv`, whose first line is `name`, `file`, `page`, `kind` with tabs between.
   `judge_pages.py set FOLDER OUT --against OLD` lays both outputs beside the picture, and `judge_pages.py score FOLDER OLD ./bp`
   counts them once they are judged.
4. **Pages set aside.** The same two commands for the set whose folder is named `held`. Only outputs that nobody has seen yet need a judge.
   Whoever changes how bloodparse reads must not look into it.

All of them stop with an error when a program doesn't run, and end with exit code 1 when only the new one fails on a file. Such a
page counts as `serious`.

The sets and the 61 documents for step 2 aren't in this repository, as most of them may not be passed on.

**A release is held if any of these is so**, as Doug decided:
- A fact that the last release read rightly is wrong now.
- One of the changed pages that were judged has become `serious`.
- On the new pages, or on those set aside, fewer are `right` than with the last release.

It goes on once the fault is mended, or once Doug has let it pass by name. What he let pass is written in the release notes. Each fault found
gets its facts, so that step 1 finds it from then on.

## Set the version
In `package.blood`, `program/commands.blood` (twice), `src/ocr/ocr_cache.blood`, `packages/node/package.json` and `package-lock.json` (twice),
`packages/python/pyproject.toml`, and `packages/blood/README.md` and `packages/blood/sample/package.blood`, whose tag has to be the coming
one. `CHANGELOG.md` gets the date, `scripts/readme_images.py --demo` draws the README's badge, and its
`alt` text in `README.md` names the version too. `scripts/test_blood_package.sh` stops
when the first two and the sample don't agree.

## Make the files
On Linux on x86-64, with Docker:

```sh
scripts/setup.sh && scripts/build_portable.sh    # ./bp, built on a system of 2018 so that it runs on older ones
scripts/build_packages.sh publishable            # an archive, a wheel and two Node packages in packages/dist
scripts/test_packages.sh
```

On a Mac with Apple Silicon:

```sh
scripts/setup.sh && scripts/build_release.sh
scripts/build_packages.sh publishable
scripts/without_mac_fonts.sh scripts/test_packages.sh
```

Then bring both `packages/dist` together, which also writes the checksums, the Homebrew formula and its bottle for Macs:

```sh
scripts/collect_release.sh release DIST_OF_LINUX DIST_OF_MAC
```

`scripts/test_install.sh release` installs from that folder on clean systems with older and newer Linux, in every way there is.

## Publish
In this order, since each step uses the one before. The version is `0.1.0` here.

1. **GitHub.** Make a release with the tag `v0.1.0` on the commit that was built, not marked as a pre-release, with all files
   of `release/github`. The install script and the formula download from it. That includes the bottle, whose name ends in
   `.bottle.tar.gz`: without it, Homebrew refuses to install on a Mac with an older Xcode.
2. **npm.** Once: an account with two-factor authentication, and a free organization `bloodparse`
   (npmjs.com, "Add an Organization"), which the packages with the programs are under. Then `npm login`, and:

   ```sh
   npm publish --access public ./release/npm/bloodparse-linux-x64-0.1.0.tgz
   npm publish --access public ./release/npm/bloodparse-darwin-arm64-0.1.0.tgz
   npm publish --access public ./release/npm/bloodparse-0.1.0.tgz    # last, as it depends on the others
   ```

   Each asks for a confirmation in the browser. No token is needed. npm then scans each package, which can take 15 minutes. Until
   then a new name shows a version `0.0.0-stage` or isn't found: wait, and don't publish again.
3. **PyPI.** Once: an account with two-factor authentication, and a token at pypi.org/manage/account/token. The first one has to
   be for the whole account; after the first upload, replace it with one for this project only. Then
   `uvx twine upload release/pypi/*`, with the token as the password. Nobody else needs to see it.
4. **Homebrew.** Once: a public repository `homebrew-tap`. Put `release/bloodparse.rb` in it as `Formula/bloodparse.rb`,
   once the files are on GitHub.
5. Try each on a system that never had it: `npm install -g bloodparse`, `pip install bloodparse`, the install script and
   `brew install doug-andrade/tap/bloodparse`.

## What a Mac says about it
The programs aren't signed with a Developer ID of Apple's, only "ad hoc". macOS checks a program for that signature when it was
marked as a download, which browsers do and `curl`, npm, pip and Homebrew's formulas don't. So the archive from the release page,
downloaded with a browser, is blocked at the first start, until its mark is taken off:
`xattr -dr com.apple.quarantine bloodparse`. The install script is the easier way.
