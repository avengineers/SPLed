"""The selftests of the build script report pytest's verdict through their exit code.

Each test runs the real build script, build.ps1 on Windows and build.sh elsewhere, and the real
pytest in a throwaway project.
"""

import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = [
    pytest.mark.unittests,
    pytest.mark.gate_develop_pr,
    pytest.mark.gate_develop_push,
    pytest.mark.gate_develop_nightly,
    pytest.mark.gate_release_pr,
    pytest.mark.gate_release,
]

WINDOWS = sys.platform == "win32"
bash_only = pytest.mark.skipif(WINDOWS, reason="only build.sh looks for pytest in several places")

REPOSITORY = Path(__file__).parents[1]
PYTHON = shlex.quote(sys.executable)

PASSING_TEST = """
import pytest

@pytest.mark.gate_develop_pr
def test_sample():
    assert True
"""

FAILING_TEST = """
import pytest

@pytest.mark.gate_develop_pr
def test_sample():
    assert False
"""

FIXTURE_ERROR_TEST = """
import pytest

@pytest.fixture
def broken():
    raise RuntimeError("broken fixture")

@pytest.mark.gate_develop_pr
def test_sample(broken):
    pass
"""

IMPORT_ERROR_TEST = """
import does_not_exist
import pytest

@pytest.mark.gate_develop_pr
def test_sample():
    pass
"""

UNMARKED_TEST = """
def test_sample():
    assert True
"""


@pytest.fixture
def project(tmp_path):
    """A project with the repository's build script, without a Python environment."""
    if WINDOWS:
        shutil.copy(REPOSITORY / "build.ps1", tmp_path / "build.ps1")
        (tmp_path / ".bootstrap").mkdir()
        shutil.copy(REPOSITORY / ".bootstrap" / "utils.ps1", tmp_path / ".bootstrap" / "utils.ps1")
    else:
        shutil.copy(REPOSITORY / "build.sh", tmp_path / "build.sh")
    (tmp_path / "pytest.ini").write_text("[pytest]\nmarkers =\n    gate_develop_pr: sample gate\n")
    return tmp_path


def add_executable(path: Path, script: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/bash\n{script}\n")
    path.chmod(0o755)


def add_venv(project: Path) -> None:
    if WINDOWS:
        add_windows_venv(project)
        return
    add_executable(project / ".venv" / "bin" / "python", f'exec {PYTHON} "$@"')


def add_windows_venv(project: Path) -> None:
    """The files build.ps1 needs from an installation; its environment script puts pytest on the PATH."""
    scripts = project / ".venv" / "Scripts"
    scripts.mkdir(parents=True)
    (scripts / "pypeline.cmd").write_text("@exit /b 0\n")
    (scripts / "pytest.cmd").write_text(f'@"{sys.executable}" -m pytest %*\n')
    (project / "build").mkdir()
    (project / "build" / "env_setup.ps1").write_text(f'$env:PATH = "{scripts};$env:PATH"\n')


def add_poetry(project: Path) -> None:
    """A poetry that only knows 'poetry run pytest'."""
    add_executable(
        project / "bin" / "poetry",
        f'[ "$1 $2" = "run pytest" ] || exit 64\nshift 2\nexec {PYTHON} -m pytest "$@"',
    )


def add_pytest_on_path(project: Path) -> None:
    add_executable(project / "bin" / "pytest", f'exec {PYTHON} -m pytest "$@"')


def add_sample_test(project: Path, source: str) -> None:
    (project / "test_sample.py").write_text(source)


def run(project: Path, *command: str) -> subprocess.CompletedProcess:
    # build.ps1 turns the Jenkins variables of a release branch into a test filter.
    ignored = {"PYTEST_ADDOPTS", "BRANCH_NAME", "CHANGE_ID", "CHANGE_TARGET"}
    env = {key: value for key, value in os.environ.items() if key not in ignored}
    if not WINDOWS:
        env["PATH"] = f"{project / 'bin'}:/usr/bin:/bin"
    return subprocess.run(command, check=False, cwd=project, env=env, capture_output=True, text=True)


def run_selftests(project: Path) -> subprocess.CompletedProcess:
    if WINDOWS:
        powershell = ("powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File")
        return run(project, *powershell, str(project / "build.ps1"), "-selftests", "-marker", "gate_develop_pr")
    return run(project, "./build.sh", "--selftests", "--marker", "gate_develop_pr")


def output(result: subprocess.CompletedProcess) -> str:
    return result.stdout + result.stderr


def test_all_tests_pass_exits_zero(project):
    # Arrange
    add_venv(project)
    add_sample_test(project, PASSING_TEST)

    # Act
    result = run_selftests(project)

    # Assert
    assert result.returncode == 0, output(result)


def test_failed_test_exits_with_pytest_code(project):
    # Arrange
    add_venv(project)
    add_sample_test(project, FAILING_TEST)

    # Act
    result = run_selftests(project)

    # Assert
    assert result.returncode == 1, output(result)


def test_fixture_error_exits_with_pytest_code(project):
    # Arrange
    add_venv(project)
    add_sample_test(project, FIXTURE_ERROR_TEST)

    # Act
    result = run_selftests(project)

    # Assert
    assert result.returncode == 1, output(result)


def test_import_error_exits_with_pytest_code(project):
    # Arrange
    add_venv(project)
    add_sample_test(project, IMPORT_ERROR_TEST)

    # Act
    result = run_selftests(project)

    # Assert
    assert result.returncode == 2, output(result)


def test_no_test_selected_exits_with_pytest_code(project):
    # Arrange
    add_venv(project)
    add_sample_test(project, UNMARKED_TEST)

    # Act
    result = run_selftests(project)

    # Assert
    assert result.returncode == 5, output(result)


def test_failed_test_still_writes_junit_report(project):
    # Arrange
    add_venv(project)
    add_sample_test(project, FAILING_TEST)

    # Act
    result = run_selftests(project)

    # Assert
    assert result.returncode == 1, output(result)
    report = (project / "test" / "output" / "test-report.xml").read_text()
    assert 'failures="1"' in report, output(result)


@bash_only
def test_failed_test_through_poetry_exits_with_pytest_code(project):
    # Arrange
    add_poetry(project)
    add_sample_test(project, FAILING_TEST)

    # Act
    result = run_selftests(project)

    # Assert
    assert result.returncode == 1, output(result)


@bash_only
def test_failed_test_through_pytest_on_path_exits_with_pytest_code(project):
    # Arrange
    add_pytest_on_path(project)
    add_sample_test(project, FAILING_TEST)

    # Act
    result = run_selftests(project)

    # Assert
    assert result.returncode == 1, output(result)
