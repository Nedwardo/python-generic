

import json
from pathlib import Path
from typing import Any

import pandas as pd
import polars as pl

test_data = Path(__file__).parent / "test_data"


def get_storage_type(arg: Any) -> str:
    to_iter = []
    if isinstance(arg, dict):
        to_iter = list(arg.values())
        to_iter += arg.keys()
    elif isinstance(arg, (list, tuple)):
        to_iter = list(arg)
    else:
        to_iter = [arg]

    if any(isinstance(item, tuple | list | dict) for item in to_iter):
        to_reduce = to_iter.copy()
        to_iter = []
        for item in to_reduce:
            if isinstance(item, list | dict):
                to_iter.append(get_storage_type(item))
            else:
                to_iter.append(item)

    if all(isinstance(item, str | int | bool) or item is None for item in to_iter):
        return "json"

    types = {type(item) for item in to_iter}
    if not len(types) == 1:
        raise TypeError("Mixed types in nested structure")
    t = types.pop()
    if t == pl.DataFrame:
        return "pl.df"
    elif t == pd.DataFrame:
        return "pd.df"

    raise TypeError(f"Unsupported type for serialization: {t}")


def write_out_args(file_name: Path, args: tuple[Any] | None = None, kwargs: dict[str, Any] | None = None) -> None:
    types_to_store = set()
    combined: dict[str, Any] = {}
    if args is not None:
        types_to_store.add(get_storage_type(args))
        args_as_dict = dict(zip(range(len(args)), args, strict=True))
        args_as_str_dict = {str(k): v for k, v in args_as_dict.items()}
        combined.update(args_as_str_dict)
    if kwargs is not None and len(kwargs) > 0:
        types_to_store.add(get_storage_type(kwargs))
        combined.update(kwargs)

    if len(types_to_store) > 1:
        raise TypeError("Mixed storage types between args and kwargs")
    type_to_store = types_to_store.pop()

    if type_to_store == "json":
        if len(combined) == 1 and isinstance(combined, dict | list):
            if isinstance(combined, dict):
                combined = combined.values()  # type: ignore
            combined = next(iter(combined))  # type: ignore
        with open(file_name.with_suffix(".json"), "w") as f:
            json.dump(combined, f, indent=4, ensure_ascii=False)

    elif type_to_store == "pl.df" and len(combined) == 1:
        only_value = next(iter(combined.values()))
        assert isinstance(only_value, pl.DataFrame)
        only_value.write_csv(file_name.with_suffix(".csv"))

    elif type_to_store == "pd.df" and len(combined) == 1:
        only_value = next(iter(combined.values()))
        assert isinstance(only_value, pd.DataFrame)
        only_value.to_csv(file_name.with_suffix(".csv"))

    else:
        raise TypeError("Unsupported mixed storage type for serialization / lazy")


def save_test_data_serializable(func):
    func_name = func.__name__
    input_data_dir = test_data / f"{func_name}_input.json"
    output_data_dir = test_data / f"{func_name}_output"

    def wrapper(*args, **kwargs):
        write_out_args(input_data_dir, args, kwargs)
        result = func(*args, **kwargs)
        write_out_args(output_data_dir, result)
        return result
    return wrapper
