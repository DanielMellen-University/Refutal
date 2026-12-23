"""Built-in, inspectable recipes; configuration cannot supply shell commands."""

from dataclasses import dataclass, replace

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
RUSTC = ToolSpec("rustc", "install the matching Rust compiler toolchain (https://rustup.rs/)")


def cargo_recipe() -> Recipe:
    options = ("--manifest-path", "src/Cargo.toml", "--target-dir", "build/cargo", "--locked", "--offline")
    return Recipe(
        Language.RUST,
        ("Cargo.toml", "Cargo.lock", "src"),
        (Command(CARGO, ("build", *options)),),
        (Command(CARGO, ("test", *options)),),
        prerequisites=(RUSTC,),
    )


RELIC = ToolSpec(
    "relic",
    "build and install the matching Relic host from the checkout's pinned version, then put it on PATH",
)


def desktop_recipe() -> Recipe:
    # The desktop's CMake config finds an installed Relic host and registers
    # its golden tests; it does not build/download the host itself.
    recipe = cmake_recipe(Language.RELIC, ("shell/desktop.relic",))
    configure = replace(recipe.build[0], tool_paths=(("-DRELIC_EXE:FILEPATH", RELIC),))
    return replace(recipe, build=(configure,), prerequisites=(RELIC,))


@dataclass(frozen=True)
class Target:
    key: str
    repo: str
    recipe: Recipe
    unavailable: str | None = None


_TARGETS = (
    Target("relic", "DanielMellen-University/Relic", cmake_recipe(Language.C, ("runtime/c",))),
    Target("wiretap", "DanielMellen-University/Wiretap", cmake_recipe(Language.C, ("src",))),
    Target("bedrock", "DanielMellen-University/Bedrock", cargo_recipe()),
    Target("ballot", "DanielMellen-University/Ballot", cargo_recipe()),
    Target("silicon", "DanielMellen-University/Silicon", cargo_recipe()),
    Target(
        "monolith", "DanielMellen-University/MONOLITH", cmake_recipe(Language.CPP, ("src",)),
        "MONOLITH's stock build downloads stb_image.h; an upstream, reviewed offline recipe is required",
    ),
    Target("m0n0lith-2", "DanielMellen-University/M0N0LITH-2", desktop_recipe()),
)


def targets() -> tuple[Target, ...]:
    return _TARGETS


def get_target(name: str) -> Target:
    for target in _TARGETS:
        if name.lower() in (target.key, target.repo.lower()):
            return target
    raise InputError(f"unknown repository adapter target {name!r}")
