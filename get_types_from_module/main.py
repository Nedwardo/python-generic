import os
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from types_from_module import FunctionTypes, get_types_from_module, stringify_function_types


class ModuleType(StrEnum):
    TEST_FUNCTIONS = "tests"  # TODO: why would I ever use this?
    HELPER_FUNCTIONS = "helper"
    ALL = "all"

    def to_include_pattern(self) -> str:
        if self == ModuleType.HELPER_FUNCTIONS:
            return "*_helper_functions.py"
        elif self == ModuleType.TEST_FUNCTIONS:
            return "test_*.py"
        elif self == ModuleType.ALL:
            return "*.py"
        else:
            raise ValueError(f"Unknown ModuleType: {self}")

    def to_exclude_pattern(self) -> str | None:
        if self != ModuleType.TEST_FUNCTIONS:
            return "test*.py"
        else:
            return None


@dataclass
class FilePatterns:
    includes: list[str]
    excludes: list[str]

    @classmethod
    def from_inputs(
        cls,
        module_type: ModuleType,
        pattern_to_exclude: list[str] | str | None,
        pattern_to_include: list[str] | str | None,
    ) -> "FilePatterns":
        includes = (
            [pattern_to_exclude]
            if isinstance(pattern_to_exclude, str)
            else (pattern_to_exclude or [])
        ) + [module_type.to_include_pattern()]
        excludes = (
            [pattern_to_include]
            if isinstance(pattern_to_include, str)
            else (pattern_to_include or [])
        )

        if pattern := module_type.to_exclude_pattern():
            excludes.append(pattern)

        return FilePatterns(includes=includes, excludes=excludes)

    def filter(self, files: Iterator[Path]) -> Iterator[Path]:
        for file in files:
            if any(file.match(exclude_pattern) for exclude_pattern in self.excludes) or not any(
                file.match(include_pattern) for include_pattern in self.includes
            ):
                continue
            yield file


def _get_types_from_files(file: Path) -> FunctionTypes:
    spec = spec_from_file_location(file.stem, file)
    if spec is None or spec.loader is None:
        raise ImportError(f"Could not load spec for file: {file}")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)

    return get_types_from_module(module)


def _get_types_from_paths(files: Iterator[Path]) -> dict[str, FunctionTypes]:
    types_dict = {}
    for file in files:
        types_dict[file.stem] = _get_types_from_files(file)
    return types_dict


def only_unserializable_types(types_dict: set[FunctionTypes]) -> set[FunctionTypes]:
    return types_dict


def main(
    folder_name: str | Path,
    scrapes_dir: str | Path | None = None,
    module_type: ModuleType | None = None,
    pattern_to_exclude: list[str] | str | None = None,
    pattern_to_include: list[str] | str | None = None,
) -> dict[str, FunctionTypes]:
    folder_name = Path(folder_name)
    module_type = module_type or ModuleType.ALL
    scrapes_dir = Path(scrapes_dir or os.getenv("AIRFLOW_DAGS") or "/home/user/scrapes/dags")
    target_folder = scrapes_dir / folder_name

    includes = FilePatterns.from_inputs(module_type, pattern_to_exclude, pattern_to_include)
    return _get_types_from_paths(file for file in includes.filter(target_folder.rglob("*")))


if __name__ == "__main__":
    import json

    dag = "meti_electric_power_survey_statistics"
    sub_folder = "meti_electric_power_survey_statistics_1_1/"
    output = main(
        dag,
        module_type=ModuleType.HELPER_FUNCTIONS,
        pattern_to_include="meti_electric_power_survey_statistics_1_1",
    )
    serialized_output = {file: stringify_function_types(function_type) for file, function_type in output.items()}

    print(json.dumps(serialized_output, indent=4))
