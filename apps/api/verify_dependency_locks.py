"""Validate Linux/Python 3.12 lock scope and installed CI dependency closure."""
import re
import tomllib
from importlib.metadata import distribution, distributions
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

ROOT = Path(__file__).resolve().parent


def read_pins(filename: str) -> dict[str, str]:
    pins: dict[str, str] = {}
    for line in (ROOT / filename).read_text().splitlines():
        if not line.strip() or line.lstrip().startswith(("#", "--hash=")):
            continue
        match = re.fullmatch(r"([a-zA-Z0-9_.-]+)==([^\s]+)\s+\\", line)
        if match is None:
            raise ValueError(f"Unexpected pin syntax in {filename}: {line}")
        name, version = match.groups()
        key = canonicalize_name(name)
        if key in pins:
            raise ValueError(f"Duplicate pin in {filename}: {name}")
        pins[key] = version
    return pins


def verify_closure(requirements: list[str], pins: dict[str, str]) -> None:
    visited: set[tuple[str, tuple[str, ...]]] = set()

    def visit(req: Requirement) -> None:
        name = canonicalize_name(req.name)
        key = (name, tuple(sorted(req.extras)))
        if key in visited:
            return
        version = pins.get(name)
        if version is None or not req.specifier.contains(version, prereleases=True):
            raise ValueError(f"Missing or incompatible locked dependency: {req}")
        installed = distribution(name)
        if installed.version != version:
            raise ValueError(f"Installed {name} {installed.version}; expected {version}")
        visited.add(key)
        for text in installed.requires or []:
            dependency = Requirement(text)
            if dependency.marker is None or any(
                dependency.marker.evaluate({"extra": extra})
                for extra in ("", *req.extras)
            ):
                visit(dependency)

    for text in requirements:
        req = Requirement(text)
        if req.marker is None or req.marker.evaluate():
            visit(req)
    unused = set(pins) - {name for name, _ in visited}
    if unused:
        raise ValueError(f"Unused locked dependencies: {sorted(unused)}")


def main() -> None:
    runtime = read_pins("requirements-runtime.txt")
    ci = read_pins("requirements-ci.txt")
    if any(ci.get(name) != version for name, version in runtime.items()):
        raise ValueError("Runtime dependency versions diverge from CI")
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    verify_closure(project["dependencies"], runtime)
    verify_closure(project["dependencies"] + project["optional-dependencies"]["dev"], ci)
    installed = {
        canonicalize_name(d.metadata["Name"]): d.version
        for d in distributions()
        if canonicalize_name(d.metadata["Name"]) not in {"pip", canonicalize_name(project["name"])}
    }
    if installed != ci:
        raise ValueError("CI environment contains unpinned or mismatched packages")
    print(f"Verified {len(runtime)} runtime and {len(ci)} CI dependency pins")


if __name__ == "__main__":
    main()
