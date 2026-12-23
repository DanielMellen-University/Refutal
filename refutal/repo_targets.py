"""Built-in, inspectable recipes; configuration cannot supply shell commands."""

from dataclasses import dataclass

from .jsonio import InputError
from .repo_adapter import Command, Language, Recipe
from .repo_tools import ToolSpec

CMAKE = ToolSpec("cmake", "install CMake 3.20 or newer (https://cmake.org/download/)")
CTEST = ToolSpec("ctest", "install CMake, which provides CTest (https://cmake.org/download/)")


def cmake_recipe(language: Language, markers: tuple[str, ...], *options: str) -> Recipe:
    return Recipe(
        language,
        ("CMakeLists.txt", *markers),
        (
            Command(CMAKE, ("-S", "src", "-B", "build", "-DCMAKE_BUILD_TYPE=Release", *options)),
            Command(CMAKE, ("--build", "build", "--config", "Release", "--parallel", "2")),
        ),
        (Command(CTEST, ("--test-dir", "build", "-C", "Release", "--output-on-failure", "--no-tests=error")),),
        ("build/Testing/Temporary/LastTest.log",),
    )


CARGO = ToolSpec("cargo", "install Rust and Cargo (https://rustup.rs/)")


def cargo_recipe() -> Recipe:
    options = ("--manifest-path", "src/Cargo.toml", "--target-dir", "build/cargo", "--locked", "--offline")
    return Recipe(
        Language.RUST,
        ("Cargo.toml", "Cargo.lock", "src"),
        (Command(CARGO, ("build", *options)),),
        (Command(CARGO, ("test", *options)),),
    )


@dataclass(frozen=True)
class Target:
    key: str
    repo: str
    recipe: Recipe


_TARGETS = (
    Target("relic", "DanielMellen-University/Relic", cmake_recipe(Language.C, ("runtime/c",))),
    Target("wiretap", "DanielMellen-University/Wiretap", cmake_recipe(Language.C, ("src",))),
    Target("bedrock", "DanielMellen-University/Bedrock", cargo_recipe()),
    Target("ballot", "DanielMellen-University/Ballot", cargo_recipe()),
    Target("silicon", "DanielMellen-University/Silicon", cargo_recipe()),
    Target("monolith", "DanielMellen-University/MONOLITH", cmake_recipe(Language.CPP, ("src",))),
)


def targets() -> tuple[Target, ...]:
    return _TARGETS


def get_target(name: str) -> Target:
    for target in _TARGETS:
        if name.lower() in (target.key, target.repo.lower()):
            return target
    raise InputError(f"unknown repository adapter target {name!r}")
