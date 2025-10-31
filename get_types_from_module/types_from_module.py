import inspect
from collections.abc import Generator
from inspect import Signature
from types import EllipsisType, GenericAlias, ModuleType, NoneType, NotImplementedType, UnionType
from typing import TypedDict, TypeGuard, get_args

FancyNoneType = EllipsisType | NoneType | NotImplementedType  # type: ignore
FlatAnnotationType = type | FancyNoneType | GenericAlias | UnionType
LayeredAnnotationType = GenericAlias | UnionType
AnnotationType = FlatAnnotationType | LayeredAnnotationType


def is_fancy_none_type(annotation_type: object) -> TypeGuard[FancyNoneType]:
    return isinstance(annotation_type, (EllipsisType, NoneType, NotImplementedType))


def is_layered_annotation_type(annotation_type: AnnotationType) -> TypeGuard[LayeredAnnotationType]:
    return hasattr(annotation_type, "__args__")


def iter_through_function_signatures(module: ModuleType) -> Generator[Signature, None, None]:
    for _, function_object in inspect.getmembers(module, inspect.isfunction):
        yield inspect.signature(function_object)


def get_function_input_types(module: ModuleType) -> set[FlatAnnotationType]:
    return {
        parameter_type
        for func in iter_through_function_signatures(module)
        for parameter in func.parameters.values()
        for parameter_type in parse_type_annotation(parameter.annotation)
    }


def get_function_output_types(module: ModuleType) -> set[FlatAnnotationType]:
    return {
        annotated_type
        for func in iter_through_function_signatures(module)
        for annotated_type in parse_type_annotation(func.return_annotation)
    }


def parse_type_annotation(type_annotation: AnnotationType) -> set[FlatAnnotationType]:
    if isinstance(type_annotation, NotImplementedType):
        print("A")
    if not isinstance(type_annotation, get_args(AnnotationType)):
        print(
            f"Unsure wtf is going on here? testing: {type_annotation}, type: {type(type_annotation)}"
        )
        return set()

    if not is_layered_annotation_type(type_annotation):
        return {type_annotation}

    types = set()
    for arg in set(type_annotation.__args__):
        types.update(parse_type_annotation(arg))

    if isinstance(type_annotation, GenericAlias):
        types.add(type_annotation.__origin__)

    types.add(type_annotation)
    return types


def _unpack_flat_annotation_type(annotation_type: FlatAnnotationType) -> type | None:
    if is_fancy_none_type(annotation_type):
        return None
    return annotation_type  # type: ignore


class FunctionTypes(TypedDict):
    input_types: set[type | None]
    output_types: set[type | None]


def get_types_from_module(module: ModuleType) -> FunctionTypes:
    return {
        "input_types": {
            _unpack_flat_annotation_type(annotation_type)
            for annotation_type in get_function_input_types(module)
        },
        "output_types": {
            _unpack_flat_annotation_type(annotation_type)
            for annotation_type in get_function_output_types(module)
        },
    }


def stringify_function_types(function_types: FunctionTypes) -> dict[str, list[str]]:
    return {
        "input_types": [str(t) for t in function_types["input_types"]],
        "output_types": [str(t) for t in function_types["output_types"]],
    }
