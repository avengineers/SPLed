import re
from pathlib import Path
from typing import Generator

import pytest
from spl_core.test_utils.spl_build import SplBuild
from spl_core.test_utils.artifacts_archiver import ArtifactsArchiver

from report_checks import built_component_pages, check_variant_report, linked_component_pages

ADD_SOURCE_CALL = re.compile(r"\bspl_add_source\s*\(")


class Test_Disco:
    variant: str = "Disco"
    components: list[str] = [
        "components/light_controller",
        "components/main_control_knob",
        "components/power_button",
        "components/power_signal_processing",
    ]

    # Features that guard document content, from variants/Disco/config.txt.
    features: dict[str, bool] = {
        "BLINKING": True,
        "BRIGHTNESS_ADJUSTMENT_ENABLED": False,
        "BRIGHTNESS_ADJUSTMENT_MANUAL": False,
        "BRIGHTNESS_ADJUSTMENT_AUTOMATIC": False,
        "AUTO_OFF": False,
    }
    # Integrations declared in variants/Disco/parts.cmake (test kit).
    integrations: list[str] = ["test/spled_integration"]
    # Components in variants/Disco/parts.cmake that have doc/index.md.
    documented_components: list[str] = [
        "components/light_controller",
        "components/main_control_knob",
        "components/power_button",
        "components/power_signal_processing",
    ]
    # Integrations that have doc/index.md.
    documented_integrations: list[str] = ["test/spled_integration"]

    @pytest.fixture(scope="class")
    def archiver(self) -> Generator[ArtifactsArchiver, None, None]:
        archiver_instance = ArtifactsArchiver()
        out_dir = Path("build", self.variant)
        archiver_instance.add_archive(
            out_dir=out_dir,
            archive_filename=self.variant.replace("/", "__") + ".7z",
        )
        # Create artifacts catalog
        archiver_instance.create_artifacts_json(self.variant, out_dir)
        yield archiver_instance
        # Create archive and RT upload JSON after all tests in the class have completed
        archiver_instance.create_archive()

    @pytest.mark.parametrize(
        ("build_type"),
        [
            pytest.param("Debug", marks=[pytest.mark.build_debug, pytest.mark.gate_develop_pr, pytest.mark.gate_develop_push, pytest.mark.gate_develop_nightly, pytest.mark.gate_release_pr, pytest.mark.gate_release]),
            pytest.param("Release", marks=[pytest.mark.build_release, pytest.mark.gate_release_pr, pytest.mark.gate_release]),
        ],
    )
    def test_build(self, build_type, archiver: ArtifactsArchiver):
        # Arrange
        spl_build: SplBuild = SplBuild(
            variant=self.variant,
            build_kit="prod",
            build_type=build_type,
            target="all",
        )
        artifacts = spl_build.get_variant_artifacts()
        artifacts.extend(
            [
                spl_build.build_dir / "spled.exe",
                spl_build.build_dir / "kconfig",
            ]
        )
        archiver.register(artifacts=artifacts)

        # Act
        result = spl_build.execute()

        # Assert
        assert result == 0, "Building failed"

        for artifact in artifacts:
            assert artifact.exists(), f"Variant artifact {artifact} does not exist"

    @pytest.mark.unittests
    def test_unittests(self):
        # Arrange
        spl_build: SplBuild = SplBuild(
            variant=self.variant,
            build_kit="test",
            build_type="Debug",
            target="unittests",
        )

        # Act
        result = spl_build.execute()

        # Assert
        assert result == 0, "Building unittests failed"
        artifacts = spl_build.get_components_artifacts(self.components)
        for artifact in artifacts:
            assert artifact.exists(), f"Artifact {artifact} does not exist"

    @pytest.mark.integration_tests
    def test_integration_tests(self):
        # Arrange
        spl_build: SplBuild = SplBuild(
            variant=self.variant,
            build_kit="test",
            build_type="Debug",
            target="integration_tests",
        )

        # Act
        result = spl_build.execute()

        # Assert
        assert result == 0, "Building integration_tests failed"
        for integration in self.integrations:
            cmake_lists = (Path(integration) / "CMakeLists.txt").read_text(encoding="utf-8")
            assert not ADD_SOURCE_CALL.search(cmake_lists), f"{integration} adds source files instead of components"
        artifacts = spl_build.get_components_artifacts(self.integrations)
        assert artifacts, "No integration artifacts found"
        for artifact in artifacts:
            assert artifact.exists(), f"Artifact {artifact} does not exist"

    @pytest.mark.reports
    @pytest.mark.gate_develop_pr
    @pytest.mark.gate_develop_push
    @pytest.mark.gate_develop_nightly
    @pytest.mark.gate_release_pr
    @pytest.mark.gate_release
    def test_reports(self, archiver: ArtifactsArchiver):
        # Arrange
        spl_build: SplBuild = SplBuild(
            variant=self.variant,
            build_kit="test",
            build_type="Debug",
            target="reports",
        )
        artifacts_to_be_archived = [spl_build.build_dir / "reports/html"]
        for component in self.components:
            artifacts_to_be_archived.append(spl_build.build_dir / component / "junit.xml")
            artifacts_to_be_archived.append(spl_build.build_dir / component / "coverage.json")
        for integration in self.integrations:
            artifacts_to_be_archived.append(spl_build.build_dir / integration / "junit.xml")
            artifacts_to_be_archived.append(spl_build.build_dir / integration / "coverage.json")
        # add variant-level reports
        artifacts_to_be_archived.append(spl_build.build_dir / "variant-coverage.json")
        artifacts_to_be_archived.append(spl_build.build_dir / "variant-junit.xml")
        archiver.register(artifacts=artifacts_to_be_archived)

        # Act
        result = spl_build.execute()

        # Assert
        assert result == 0, "Building reports failed"
        expected_artifacts = spl_build.get_components_artifacts(self.components + self.integrations) + artifacts_to_be_archived
        for artifact in expected_artifacts:
            assert artifact.exists(), f"Artifact {artifact} does not exist"
        check_variant_report(
            spl_build.build_dir,
            variant=self.variant,
            features=self.features,
            documented_components=self.documented_components,
            documented_integrations=self.documented_integrations,
        )

    @pytest.mark.reports
    @pytest.mark.gate_develop_pr
    @pytest.mark.gate_develop_push
    @pytest.mark.gate_develop_nightly
    @pytest.mark.gate_release_pr
    @pytest.mark.gate_release
    def test_docs(self):
        # Arrange
        spl_build: SplBuild = SplBuild(
            variant=self.variant,
            build_kit="test",
            build_type="Debug",
            target="docs",
        )
        html_dir = spl_build.build_dir / "docs/html"

        # Act
        result = spl_build.execute()

        # Assert
        assert result == 0, "Building docs failed"
        components_index = (html_dir / "doc/components/index.html").read_text(encoding="utf-8")
        assert linked_component_pages(components_index) == set(self.documented_components)
        integrations_index = (html_dir / "doc/integrations/index.html").read_text(encoding="utf-8")
        assert linked_component_pages(integrations_index) == set(self.documented_integrations)
        assert built_component_pages(html_dir) == set(self.documented_components) | set(self.documented_integrations)
