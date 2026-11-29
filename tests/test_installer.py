"""Guards for the install recipe and the repo's documentation contract.

Checks that `environment.yml` still installs without a compiler or git, and that the docs
(the installation page in docs/, the short README, CONTRIBUTING, the license
table) keep describing the real moving parts. All offline and fast.
"""
import os

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(name):
    with open(os.path.join(REPO, name), encoding="utf-8") as f:
        return f.read()


def test_env_yml_is_compile_free_and_git_free():
    # Regression: git-URL deps need git, which fresh Macs lack, and compiled
    # deps broke on user machines. BEAT THIS! comes from PyPI in both recipes
    # (PyPI rejects direct-URL dependencies); nothing may need git, a compiler,
    # a URL, or a wheel bundled in the repository.
    yml = _read("environment.yml")
    assert "git+" not in yml, "a git dependency crept back into environment.yml"
    assert "madmom" not in yml and "cython" not in yml, \
        "madmom (or its build dep cython) crept back into environment.yml"
    assert "beat-this==" in yml, "environment.yml must pin beat-this from PyPI"
    for name in ("environment.yml", "pyproject.toml"):
        assert "@ https://" not in _read(name), f"{name} has a direct-URL dependency again"
    assert "./wheels" not in yml and not os.path.isdir(os.path.join(REPO, "wheels")), \
        "the bundled-wheels folder was removed; nothing should reference it"


def test_installation_page_mentions_the_moving_parts():
    # pip is the main route; conda is the alternative for people who already
    # use it. The guide lives on the documentation site (docs/installation.md).
    s = _read("docs/installation.md")
    for needle in ("python.org", 'install -e ".[test]"',
                   "externally-managed-environment",    # the case that needs a venv
                   "requires a different Python",       # pip's words for a Python outside the range
                   "macOS 15",                          # the Essentia wheels need it
                   "mireasy-download-models", "run_tests.py", "mireasy --demo",
                   "conda env create -f environment.yml", "conda activate mireasy",
                   "Linux and Mac", "Apple Silicon", "Windows is not supported"):
        assert needle in s, f"docs/installation.md no longer mentions: {needle}"


def test_readme_gives_the_install_line_and_links_the_guide():
    readme = _read("README.md")
    assert "pip install " in readme
    assert "mireasy-download-models" in readme and "mireasy --demo" in readme
    assert "https://mireasy.readthedocs.io/en/latest/installation.html" in readme


def test_contributing_md_covers_the_basics():
    s = _read("CONTRIBUTING.md")
    for needle in ("github.com/Atilik/mireasy/issues", "New issue",
                   "pull request", "MIREASY_RUN_SLOW"):
        assert needle in s, f"CONTRIBUTING.md no longer mentions: {needle}"
    assert "CONTRIBUTING.md" in _read("README.md"), \
        "README no longer points to CONTRIBUTING.md"


def _plain(name):
    """A page as one line of plain words: no bold, quote or link marks, no line breaks."""
    text = _read(name)
    for mark in ("**", "*", ">", "<"):
        text = text.replace(mark, " ")
    return " ".join(text.split())


def test_own_code_is_agpl_in_every_place_that_names_the_license():
    import tomllib
    with open(os.path.join(REPO, "pyproject.toml"), "rb") as f:
        assert tomllib.load(f)["project"]["license"] == "AGPL-3.0-only"
    license_text = _read("LICENSE.md")
    assert license_text.startswith("# GNU AFFERO GENERAL PUBLIC LICENSE")
    assert "Version 3, 19 November 2007" in license_text
    for name in ("README.md", "docs/index.md", "DEPENDENCY_LICENSES.md"):
        page = _plain(name)
        assert "GNU Affero General Public License, version 3" in page, f"{name} names another license"
        assert "BSD 3-Clause" not in page, f"{name} still names the old license"


def test_non_commercial_notice_is_in_the_readme_and_the_docs():
    notice = ("MIReasy is intended for non-commercial research. Some of the pretrained models it uses "
              "have non-commercial restrictions or unclear licensing terms. As such, the toolbox as a "
              "whole has not been cleared for commercial use.")
    for name in ("README.md", "docs/index.md", "DEPENDENCY_LICENSES.md"):
        assert notice in _plain(name), f"{name} lost the non-commercial research notice"


def test_citation_names_the_authors_and_the_current_version():
    import mireasy
    citation = ("Kucukoglu, M. A., Provias, V., Muñoz Vidal, E., Ripollés, P., & Fuentes, M. (2026). "
                "MIReasy: A music information retrieval toolbox for researchers outside MIR "
                f"(Version {mireasy.__version__}) [Computer software]. https://github.com/Atilik/mireasy")
    for name in ("README.md", "docs/index.md"):
        assert citation in _plain(name), f"{name}: the citation is missing or names another version"


def test_citation_file_agrees_with_the_package_and_the_readme():
    # GitHub builds its "Cite this repository" box from CITATION.cff, so it
    # must name the same version, license and authors as everything else.
    import re
    import tomllib
    import yaml
    import mireasy
    cff = yaml.safe_load(_read("CITATION.cff"))
    assert cff["cff-version"] == "1.2.0" and cff["type"] == "software"
    assert cff["version"] == mireasy.__version__
    with open(os.path.join(REPO, "pyproject.toml"), "rb") as f:
        project = tomllib.load(f)["project"]
    assert cff["license"] == project["license"]
    assert [a["name"] for a in project["authors"]] == \
        [f'{a["given-names"]} {a["family-names"]}' for a in cff["authors"]]
    assert cff["repository-code"] == "https://github.com/Atilik/mireasy"
    readme = _plain("README.md")
    assert cff["title"] in readme
    families = [a["family-names"] for a in cff["authors"]]
    assert families == ["Kucukoglu", "Provias", "Muñoz Vidal", "Ripollés", "Fuentes"]
    positions = [readme.index(f"{name}, ") for name in families]
    assert positions == sorted(positions), "the README lists the authors in another order"
    year = re.search(r"Fuentes, M\. \((\d{4})\)", readme).group(1)
    assert str(cff["date-released"]).startswith(year), "the year differs from the README citation"


def test_dependency_licenses_md_covers_every_direct_dep():
    s = _read("DEPENDENCY_LICENSES.md")
    for dep in ("beat_this", "demucs", "essentia", "librosa",
                "mir_eval", "pyloudnorm", "numpy", "scipy", "torch",
                "matplotlib", "sounddevice", "certifi"):
        assert dep in s, f"DEPENDENCY_LICENSES.md misses dependency: {dep}"
    for flag in ("AGPL-3.0", "CC BY-NC-SA"):
        assert flag in s, f"DEPENDENCY_LICENSES.md lost the {flag} flag"
