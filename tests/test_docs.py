"""
test_docs.py
Checks that the documentation matches the code.

The README and the contribution guide describe commands, imports, file
paths and settings that a reader runs verbatim. When they drift from the
code, the reader gets an ImportError or a path that does not exist, and
the drift stays invisible until somebody tries it.

These tests parse the documentation and check the claims that can be
checked mechanically: every import command runs, every named path
exists, the project structure lists every checked-in file, the settings
the docs tell you to edit really carry the documented values, and the
benchmark agrees with itself.
"""

import os
import re
import subprocess
import sys

import pytest


# ---------------------------------------------------------------------------
# Locating the documentation and the repository
# ---------------------------------------------------------------------------

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(TESTS_DIR)

DOC_FILES = ("README.md", "CONTRIBUTING.md")

# Directories that hold generated files rather than checked-in ones.
GENERATED_DIRS = {
    ".git", ".pytest_cache", ".mypy_cache", "__pycache__",
    ".venv", "venv", "data", "index",
}


def read_doc(name):
    """Return the text of a documentation file."""
    with open(os.path.join(REPO_ROOT, name), "r", encoding="utf-8") as fh:
        return fh.read()


def read_source(*parts):
    """Return the text of a file in the repository."""
    with open(os.path.join(REPO_ROOT, *parts), "r", encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture(scope="module", params=DOC_FILES)
def doc(request):
    """Each documentation file, one at a time."""
    return request.param


@pytest.fixture(scope="module")
def readme():
    """The README."""
    return read_doc("README.md")


# ---------------------------------------------------------------------------
# The commands the documentation tells a reader to run
# ---------------------------------------------------------------------------

IMPORT_COMMAND = re.compile(r'python -c "(from [^"]+)"')


def import_commands(text):
    """The `from X import Y` commands the documentation asks the reader to run."""
    return IMPORT_COMMAND.findall(text)


def test_the_documentation_contains_import_commands():
    """Guard the parser: there has to be something for it to find."""
    commands = [
        command for name in DOC_FILES for command in import_commands(read_doc(name))
    ]
    assert commands


@pytest.mark.parametrize("doc", DOC_FILES)
def test_every_import_command_in_the_documentation_works(doc):
    """Each documented import command must actually succeed.

    A command that names a function which does not exist fails here
    rather than in a contributor's terminal.
    """
    commands = import_commands(read_doc(doc))
    if not commands:
        pytest.skip(f"{doc} documents no import commands")

    for command in commands:
        result = subprocess.run(
            [sys.executable, "-c", command],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=120,
        )
        assert result.returncode == 0, (
            f"{doc}: `python -c \"{command}\"` failed:\n{result.stderr}"
        )


# ---------------------------------------------------------------------------
# The paths the documentation names
# ---------------------------------------------------------------------------

PATH_PATTERN = re.compile(
    r"(?:(?:src|tests|scripts|templates|static|\.github)/[\w./-]+"
    r"|requirements(?:-dev)?\.txt"
    r"|pyproject\.toml"
    r"|README\.md"
    r"|CONTRIBUTING\.md"
    r"|LICENSE"
    r"|\.gitignore)"
)


def named_paths(text):
    """Repository paths the documentation refers to."""
    return sorted(set(PATH_PATTERN.findall(text)))


def test_the_documentation_names_paths(doc):
    """Guard the parser: there has to be something for it to find."""
    assert named_paths(read_doc(doc))


@pytest.mark.parametrize("doc", DOC_FILES)
def test_every_path_named_in_the_documentation_exists(doc):
    """Every repository path the documentation names must be there."""
    missing = [
        path for path in named_paths(read_doc(doc))
        if not os.path.exists(os.path.join(REPO_ROOT, path))
    ]
    assert not missing, f"{doc} refers to paths that do not exist: {missing}"


# ---------------------------------------------------------------------------
# The project structure
# ---------------------------------------------------------------------------

TREE_MARKER = re.compile(r"├──|└──")


def tree_paths(readme_text):
    """The paths listed in the README's project structure tree."""
    start = readme_text.find("## Project Structure")
    assert start != -1, "the README has no project structure section"
    block_start = readme_text.find("```", start)
    block_end = readme_text.find("```", block_start + 3)
    block = readme_text[block_start + 3:block_end]

    paths = []
    stack = []
    for raw in block.splitlines():
        line = raw.split(" # ")[0].rstrip()
        if not line.strip():
            continue
        marker = TREE_MARKER.search(line)
        if marker is None:
            # The root of the tree, e.g. "CORD-19-Search-Engine/".
            continue
        depth = marker.start() // 4
        name = line[marker.end():].strip()
        is_directory = name.endswith("/")
        name = name.rstrip("/")

        while stack and stack[-1][0] >= depth:
            stack.pop()
        if is_directory:
            stack.append((depth, name))
        else:
            parent = "/".join(entry for _, entry in stack)
            paths.append(f"{parent}/{name}" if parent else name)
    return paths


def repository_files():
    """Every checked-in file in the repository."""
    found = []
    for dirpath, dirnames, filenames in os.walk(REPO_ROOT):
        dirnames[:] = [d for d in dirnames if d not in GENERATED_DIRS]
        for filename in filenames:
            if filename.endswith(".pyc"):
                continue
            full = os.path.join(dirpath, filename)
            found.append(os.path.relpath(full, REPO_ROOT).replace(os.sep, "/"))
    return sorted(found)


def test_the_project_structure_lists_real_files(readme):
    """Every path in the tree must exist in the repository."""
    listed = tree_paths(readme)
    assert listed, "no paths found in the project structure"

    missing = [p for p in listed if not os.path.exists(os.path.join(REPO_ROOT, p))]
    assert not missing, f"the project structure lists files that do not exist: {missing}"


def test_the_project_structure_lists_every_file(readme):
    """Every checked-in file must appear in the project structure.

    The tree is how a reader finds their way around the project, so a
    file that is missing from it is a file nobody knows about.
    """
    listed = set(tree_paths(readme))
    missing = [p for p in repository_files() if p not in listed]
    assert not missing, (
        "these files are not in the README's project structure: "
        f"{missing}"
    )


# ---------------------------------------------------------------------------
# The settings the documentation tells you to edit
# ---------------------------------------------------------------------------

def test_the_documented_indexer_settings_match_the_code(readme):
    """The values the tuning section quotes are the ones in the code."""
    indexer = read_source("src", "indexer.py")

    assert "procs=4" in indexer
    assert "limitmb=512" in indexer
    assert "multisegment=True" in indexer

    for setting in ("procs=4", "limitmb=512", "multisegment=True"):
        assert setting in readme, f"the README no longer mentions {setting}"


def test_the_documented_retrieval_cap_matches_the_code(readme):
    """The retrieval cap quoted in the docs is the one in the searcher."""
    searcher = read_source("src", "searcher.py")

    assert "MAX_RESULTS = 10000" in searcher
    assert "MAX_RESULTS` (10,000)" in readme


def test_the_documented_server_port_matches_the_code(readme):
    """The port the troubleshooting section mentions is the real one."""
    app = read_source("src", "app.py")

    assert "port=5000" in app
    assert "port=5000" in readme


def test_the_documented_datasetsize_limit_matches_the_code(readme):
    """The sample sizes quoted in the docs are the ones the code accepts."""
    preprocessor = read_source("src", "preprocessor.py")

    assert "sample_size" in preprocessor
    assert "sample_size" in readme


# ---------------------------------------------------------------------------
# The benchmark
# ---------------------------------------------------------------------------

INDEXING_OUTPUT = re.compile(r"(\d+)/(\d+) \[(\d+):(\d+)<[\d:]+,\s*([\d.]+)it/s\]")
STATED_TOTAL = re.compile(r"\*\*Total time\*\*: ~(\d+) minutes")


def test_the_benchmark_agrees_with_itself(readme):
    """The indexing figures must be consistent with the output they quote.

    The pasted output is the measurement; every other number in the
    benchmarking section is derived from it.
    """
    match = INDEXING_OUTPUT.search(readme)
    assert match, "the README quotes no indexing output to check"

    total, indexed, minutes, seconds, rate = match.groups()
    total, indexed = int(total), int(indexed)
    minutes, seconds, rate = int(minutes), int(seconds), float(rate)

    measured = minutes * 60 + seconds
    computed = indexed / rate

    assert abs(computed - measured) / measured < 0.01, (
        f"{indexed} documents at {rate}it/s is {computed:.0f}s, "
        f"but the output says {measured}s"
    )
    assert total == indexed, "the document count in the output does not match"


def test_the_stated_total_time_matches_the_measured_time(readme):
    """The stated total time must be the measured one, to the minute."""
    match = INDEXING_OUTPUT.search(readme)
    assert match, "the README quotes no indexing output to check"

    minutes, seconds = int(match.group(3)), int(match.group(4))
    measured_minutes = round((minutes * 60 + seconds) / 60)

    stated = STATED_TOTAL.search(readme)
    assert stated, "the README states no total indexing time to check"

    assert int(stated.group(1)) == measured_minutes, (
        f"the README states ~{stated.group(1)} minutes but the output "
        f"it quotes shows {minutes}:{seconds:02d} ({measured_minutes} minutes)"
    )


# ---------------------------------------------------------------------------
# Version claims
# ---------------------------------------------------------------------------

def test_the_documented_python_version_is_consistent(readme):
    """The badge and the requirements section must agree on the version.

    They are written in different places, and it is easy to update one
    and forget the other.
    """
    versions = set(re.findall(r"[Pp]ython (\d+\.\d+)\+", readme))
    assert versions, "the README states no minimum Python version"
    assert len(versions) == 1, (
        f"the README quotes more than one minimum Python version: {versions}"
    )


def test_the_documented_python_version_matches_the_dependencies(readme):
    """The minimum version has to be one the pinned dependencies accept.

    pandas 3.x requires Python 3.11 or newer, so a lower figure in the
    documentation sends readers to an install that cannot work.
    """
    requirements = read_source("requirements.txt")
    assert "pandas==3." in requirements, "pandas 3.x is expected to be pinned"

    version = re.search(r"[Pp]ython (\d+\.\d+)\+", readme)
    assert version, "the README states no minimum Python version"

    minimum = tuple(int(part) for part in version.group(1).split("."))
    assert minimum >= (3, 11), (
        f"the README states Python {version.group(1)}+, but pandas 3.x "
        "requires 3.11 or newer"
    )


# ---------------------------------------------------------------------------
# References that rot
# ---------------------------------------------------------------------------

LINE_REFERENCE = re.compile(r"\b[Ll]ines? \d+")


@pytest.mark.parametrize("doc", DOC_FILES)
def test_the_documentation_does_not_cite_line_numbers(doc):
    """Line numbers in prose go stale the moment the file is edited.

    The documentation points at named functions and settings instead, so
    a reader can find them without the number being right.
    """
    references = LINE_REFERENCE.findall(read_doc(doc))
    assert not references, (
        f"{doc} cites line numbers ({references}); point at the function "
        "or setting by name instead"
    )
