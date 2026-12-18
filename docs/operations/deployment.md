# Releasing

The maintainer's checklist for publishing `sieve-as-code` to PyPI. There is no server to deploy: users install the package on their own machine.

> 0.1.0 is released as a git tag only (`v0.1.0`); sections 3 to 5 (TestPyPI, PyPI, index verification) have not been run. Remove this note after a TestPyPI trial passes.

## Prerequisites

- `uv`, `make`, Python 3.12 or newer.
- For live checks: `proton-cli`, and the accounts described in the [developer guide](../developer-guide.md#tests-on-real-accounts).
- Accounts on [PyPI](https://pypi.org) and [TestPyPI](https://test.pypi.org), each with a verified email, two-factor login and an API token. They are separate accounts.
- For the first release: the name `sieve-as-code` is free on both sites, or already yours.

Never put a token in a file, a command argument or the shell history. The release is published by hand; CI holds no publishing token.

## 1. Prepare, in a pull request

- [ ] Version in `pyproject.toml` is the one to release ([semantic versioning](https://semver.org)); run `uv lock` after changing it.
- [ ] `CHANGELOG.md`: the section has the version and release date.
- [ ] `README.md` is the PyPI project page: status line and install steps describe the published package, and links are full URLs (relative links do not work there).
- [ ] The install section of the [user guide](../user-guide.md#install) matches.
- [ ] The tested `proton-cli` version is current in the README and user guide.
- [ ] The sdist holds only what should be public (see [section 2](#2-check)). A published file cannot be replaced.

## 2. Check

On the commit to be released:

- [ ] `make quality`
- [ ] `make live` and `make integration`, with their variables; confirm nothing important was skipped. When the tested `proton-cli` version moved, `tests/live/test_spam_matrix.py` is the Spam check; record the version in the user guide table
- [ ] CI is green
- [ ] Build into an empty directory and list the sdist:

```sh
OUT=$(mktemp -d)
uv build --out-dir "$OUT"
tar tzf "$OUT"/*.tar.gz
```

## 3. Trial on TestPyPI

Everything uploaded is public. The trial uses a release-candidate version in a temporary copy, so the repository is not changed. Use a new number (`rc2`, `rc3`) for every upload.

```sh
RC=0.1.0rc1
D=$(mktemp -d)
git clone -q . "$D/src"
(cd "$D/src" && uv version --frozen "$RC" && uv build --out-dir ../dist)

read -rs "UV_PUBLISH_TOKEN?TestPyPI token: " && export UV_PUBLISH_TOKEN   # zsh
uv publish --publish-url https://test.pypi.org/legacy/ "$D"/dist/*
unset UV_PUBLISH_TOKEN
```

Install it. Take dependencies from PyPI and only this package from TestPyPI, where anyone can upload any name:

```sh
uv venv "$D/venv"
uv pip install --python "$D/venv/bin/python" "PyYAML>=6.0.3,<7"
uv pip install --python "$D/venv/bin/python" --no-deps \
  --default-index https://test.pypi.org/simple/ "sieve-as-code==$RC"
(cd "$D" && venv/bin/sieve-as-code --version && \
  venv/bin/python -c "import sieve_as_code as s; print(s.__version__, len(s.__all__))")
```

- [ ] Both commands print the release-candidate version; the second also prints the number of public names.
- [ ] The project page reads correctly and its links work. Links point to `main`, so those to files new in this release work only after the merge.

If `pyproject.toml` has new runtime dependencies, add them to the first install command.

## 4. Publish

After the pull request is merged:

```sh
git switch main && git pull
git tag -a v0.1.0 -m "0.1.0"
git push origin v0.1.0
```

The tag runs CI and publishes nothing. When CI is green, build from the tag and upload:

```sh
D=$(mktemp -d)
git clone -q --branch v0.1.0 . "$D/src"
(cd "$D/src" && uv build --out-dir ../dist)

read -rs "UV_PUBLISH_TOKEN?PyPI token: " && export UV_PUBLISH_TOKEN
uv publish "$D"/dist/*
unset UV_PUBLISH_TOKEN
```

For the first upload the token must cover the whole account. Afterwards, replace it with one limited to this project.

## 5. Verify the release

```sh
D=$(mktemp -d)
uv venv "$D/venv"
uv pip install --python "$D/venv/bin/python" --refresh "sieve-as-code==0.1.0"
(cd "$D" && venv/bin/sieve-as-code --version && \
  venv/bin/python -c "import sieve_as_code as s; print(s.__version__, len(s.__all__))")
```

- [ ] The version is right and the import works.
- [ ] With a signed-in account, `plan` runs from the installed package (it writes nothing to Proton).
- [ ] The PyPI page reads correctly.

## If a release is bad

A published file cannot be replaced, and a version number cannot be reused.

1. **Yank** the release on PyPI (project → Releases → Options → Yank). Installers then skip it unless that exact version is requested. It is not deleted.
2. Fix, raise the version, add a changelog entry and release again.
3. Tell affected users to install the fixed or previous version: `uv tool install "sieve-as-code==X.Y.Z"`.

Leave the published tag in place. If a secret or personal data was published, yanking is not enough: revoke the secret at once, delete the release on PyPI, and treat the data as exposed.

A bad release can also have changed users' filters. The way back is [restore](../user-guide.md#backup-and-restore); say so in the changelog entry.

## Settings

The package needs no build-time or server settings. User settings are in the [user guide](../user-guide.md#configuration).
