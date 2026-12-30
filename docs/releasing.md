# Releasing

How bloodparse gets to the people who install it, and what each step needs. Publishing is Doug's decision each time: a
version that is out on npm or PyPI can't be replaced, only followed by a higher one.

## Set the version
In `package.blood`, `program/commands.blood` (twice), `packages/node/package.json` and `package-lock.json` (twice),
`packages/python/pyproject.toml`, and `packages/blood/README.md` and `packages/blood/sample/package.blood`, whose tag has to be the coming
one. `CHANGELOG.md` gets the date, `scripts/readme_images.py --demo` draws the README's badge, and its
`alt` text in `README.md` names the version too. `scripts/test_blood_package.sh` stops
when the first two and the sample don't agree.

## Let GitHub do it
`.github/workflows/release.yml` makes the files on GitHub's Linux and Mac machines, tests them, waits for an approval, and then
publishes to GitHub, npm, PyPI and Homebrew. Set the version first, and merge that. Then:

1. On the repository's page **Actions**, choose **Release** and **Run workflow**, on `main`, with the version. Or
   `gh workflow run release.yml -f version=0.1.0`.
2. When it says **Waiting**, look at the files it made (`release` at the bottom of the page), and choose **Review deployments** and
   **Approve and deploy**. Nothing is published before.
3. If a step fails after that, choose **Re-run failed jobs**: what is out already is left out.

It needs this once. No password or token of npm or PyPI is stored:

- **GitHub**, Settings, Environments: an environment `release`, with "Required reviewers" (whoever may publish) and "Deployment
  branches" set to `main` only
- **Homebrew**: a pair of keys (`ssh-keygen -t ed25519 -N "" -f tap`). The public one is a deploy key of `homebrew-tap` with write
  access, the private one the secret `HOMEBREW_TAP_KEY` of the environment `release`. Then delete both files
- **npm**, settings of each of the three packages, "Trusted Publisher": GitHub Actions, `doug-andrade`, `bloodparse`, `release.yml`,
  environment `release`, with `npm publish` allowed. Do it right before a release: it expires unless something is published within 2 days
- **PyPI**, the project's page "Publishing": the same owner, repository, file and environment

What follows are the same steps by hand.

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
