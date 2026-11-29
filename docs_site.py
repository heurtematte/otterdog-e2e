"""The documentation site (GitHub Pages), built by Zensical: ``python docs_site.py build|serve [--strict]``.

Zensical runs no MkDocs hooks, so what they did happens before it builds, in the staging directory ``.docs-site/``
(git-ignored), from the sources of the commit being built:

* the pages of docs/ (their ``<!-- site:<name> -->`` lines filled: ``nightly``, docs_nightly.dashboard_block), the home
  page generated from README.md (docs_hooks.readme_to_home, with the coverage summary of
  docs_scenarios.home_coverage) and the pages of the scenario explorer (docs_scenarios.pages); a generated page
  names its source in the front matter ``edit_url``, which the theme override docs-theme/partials/actions.html gives
  its edit button;
* every page as Python-Markdown needs it (docs_hooks.render_page): GitHub callouts as admonitions, unescaped pipes in
  table code spans, links leaving docs/ to GitHub; a link to a file missing from the repository is a problem;
* ``.docs-site/zensical.toml``: zensical.toml with the staged pages (docs_dir), the theme override copied next to them
  (custom_dir) and the nav entry of the explorer expanded into its section (docs_scenarios.expand_nav). Zensical keeps
  every path of a project below the directory of its configuration (its cache .docs-site/.cache/ too).

``build`` stages, runs ``zensical build`` into .docs-site/site/ and copies it to site/ (what the docs workflow
uploads); ``--strict`` fails on any problem of the staging and on Zensical's warnings (broken links and anchors).
``serve`` stages, runs ``zensical serve`` and stages again whenever docs/, README.md, zensical.toml, docs-theme/,
scenarios/ or tests/ change (only the files that differ are written, so the preview reloads what changed). ``make docs``
and ``make docs-serve`` run them; the docs workflow runs ``build --strict``.

Only the standard library and PyYAML (docs_scenarios) are needed at import time (pymdownx, a dependency of Zensical, is
imported by stage): tests/unit/test_docs_site.py imports this file without the docs group.
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import shutil
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import docs_hooks
import docs_nightly
import docs_scenarios

ROOT = Path(__file__).resolve().parent
CONFIG = "zensical.toml"
STAGING = ".docs-site"
THEME = "docs-theme"
SITE = "site"
DOCS = "docs"
# the sources a preview watches (their changes are staged again)
WATCHED = (DOCS, "README.md", CONFIG, THEME, "scenarios", "tests")
POLL_INTERVAL = 1.0
# the settings docs_site.py sets in the staged configuration, never in zensical.toml
STAGED_KEYS = ("docs_dir", "site_dir", "hooks")
STAGED_THEME = "theme"  # docs-theme/ copied below .docs-site/
# the page whose "## Abbreviations" table (| term | meaning |) gives every page its abbreviations (extension abbr)
GLOSSARY = "glossary.md"
_ABBREVIATION_ROW_RE = re.compile(r"^\|\s*(?P<term>[A-Za-z0-9][\w.-]*)\s*\|\s*(?P<meaning>[^|`\[\]]+?)\s*\|$")

log = logging.getLogger("docs_site")


class SiteError(RuntimeError):
    """The site cannot be staged (an invalid zensical.toml, a page where a generated one goes)."""


def read_config(text: str) -> dict[str, Any]:
    """The ``[project]`` table of zensical.toml."""
    try:
        project = tomllib.loads(text).get("project")
    except tomllib.TOMLDecodeError as exc:
        raise SiteError(f"{CONFIG}: {exc}") from None
    if not isinstance(project, dict):
        raise SiteError(f"{CONFIG}: expected a [project] table")
    return project


def toml_value(value: Any) -> str:
    """``value`` as an inline TOML value (strings, numbers, booleans, arrays and tables: what tomllib reads from
    zensical.toml)."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int | float):
        return repr(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)  # a JSON string is a TOML basic string
    if isinstance(value, list):
        return "[" + ", ".join(toml_value(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{toml_value(str(key))} = {toml_value(item)}" for key, item in value.items()) + "}"
    raise SiteError(f"{CONFIG}: cannot write a {type(value).__name__} value")


def staged_config(text: str, nav: list[Any]) -> str:
    """zensical.toml for Zensical in .docs-site/: the expanded ``nav``, the staged pages, site and theme override (paths
    below .docs-site/, where Zensical wants them)."""
    config = read_config(text)
    present = [key for key in STAGED_KEYS if key in config]
    if present:
        raise SiteError(f"{CONFIG}: {', '.join(present)} must not be set (docs_site.py sets the staged ones)")
    theme = config.get("theme") or {}
    if theme.get("custom_dir") != THEME:
        raise SiteError(f"{CONFIG}: theme.custom_dir must be {THEME} (the edit button of generated pages)")
    staged = {**config, "theme": {**theme, "custom_dir": STAGED_THEME}, "docs_dir": DOCS, "site_dir": SITE, "nav": nav}
    lines = [f"# generated by docs_site.py from {CONFIG}", "[project]"]
    return "\n".join([*lines, *(f"{toml_value(key)} = {toml_value(value)}" for key, value in staged.items())]) + "\n"


def abbreviations(glossary: str) -> list[str]:
    """The definitions ``*[TERM]: meaning`` of the extension abbr, from the rows of the table of the section
    ``## Abbreviations`` of docs/glossary.md (its header row excepted; a meaning is plain text: no code, no link)."""
    section = glossary.partition("\n## Abbreviations\n")[2].split("\n## ", 1)[0]
    rows = (_ABBREVIATION_ROW_RE.match(line.strip()) for line in section.splitlines())
    return [f"*[{row['term']}]: {row['meaning']}" for row in rows if row and row["term"] != "Abbreviation"]


def with_edit_url(markdown: str, url: str) -> str:
    """``markdown`` with ``edit_url: <url>`` in its front matter (added when it has none)."""
    line = f"edit_url: {url}\n"
    if markdown.startswith("---\n"):
        return "---\n" + line + markdown[4:]
    return f"---\n{line}---\n\n{markdown}"


@dataclass
class Staging:
    """The files of the staged site (path below .docs-site/ -> content) and the problems found while staging."""

    files: dict[str, bytes] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


class _Problems(logging.Handler):
    """Collects the warnings the staging functions log (docs_scenarios)."""

    def __init__(self, problems: list[str]) -> None:
        """Append to ``problems``."""
        super().__init__(logging.WARNING)
        self.problems = problems

    def emit(self, record: logging.LogRecord) -> None:
        """One problem per warning."""
        self.problems.append(record.getMessage())


def stage(root: Path, slugify: docs_scenarios.Slugify | None = None) -> Staging:
    """Every file of the staged site (module docstring), in memory; ``slugify``: the anchors of the toc extension
    (default pymdownx.slugs.slugify(case='lower'), as in zensical.toml)."""
    if slugify is None:
        from pymdownx.slugs import slugify as pymdownx_slugify  # a dependency of Zensical (docs group)

        slugify = pymdownx_slugify(case="lower")
    result = Staging()
    text = (root / CONFIG).read_text(encoding="utf-8")
    config = read_config(text)
    repo_url = str(config.get("repo_url") or "")
    edit = f"{repo_url.rstrip('/')}/edit/{docs_hooks.BRANCH}/"
    handler = _Problems(result.problems)
    docs_scenarios.log.addHandler(handler)
    try:
        site = docs_scenarios.load_site(root, repo_url, slugify)
        site.durations = docs_nightly.durations_from_file(root / docs_nightly.OUT)
        generated = docs_scenarios.pages(site)
    finally:
        docs_scenarios.log.removeHandler(handler)
    nav = config.get("nav")
    if not isinstance(nav, list) or not docs_scenarios.expand_nav(nav, docs_scenarios.nav(site)):
        raise SiteError(
            f'{CONFIG}: the nav must hold an entry {{ "<title>" = "{docs_scenarios.INDEX}" }} (the scenario explorer)'
        )
    result.files[CONFIG] = staged_config(text, nav).encode()
    theme = root / THEME
    for path in sorted(theme.rglob("*")):
        if path.is_file():
            result.files[f"{STAGED_THEME}/{path.relative_to(theme).as_posix()}"] = path.read_bytes()

    markdown: dict[str, str] = {}
    docs = root / DOCS
    for path in sorted(docs.rglob("*")):
        if not path.is_file():
            continue
        uri = path.relative_to(docs).as_posix()
        if path.suffix == ".md":
            markdown[uri] = path.read_text(encoding="utf-8")
        else:
            result.files[f"{DOCS}/{uri}"] = path.read_bytes()
    for uri, page in {
        docs_hooks.HOME: docs_scenarios.Generated(home_page(root, site), docs_hooks.README),
        **generated,
    }.items():
        if uri in markdown:
            raise SiteError(f"{DOCS}/{uri} must not exist: it is generated (from {page.source})")
        markdown[uri] = with_edit_url(page.markdown, edit + page.source)
    # the generated blocks of the pages of docs/ (the home page has its own, home_page)
    blocks = {"nightly": docs_nightly.dashboard_block()}
    for uri, page_text in markdown.items():
        try:
            markdown[uri] = docs_hooks.fill_site_blocks(page_text, blocks, f"{DOCS}/{uri}")
        except ValueError as exc:
            raise SiteError(str(exc)) from None
    # appended to the staged pages only: the sources keep GitHub-flavored Markdown, where they would show verbatim
    defined = "\n".join(abbreviations(markdown.get(GLOSSARY, "")))
    for uri, text in markdown.items():
        rendered, missing = docs_hooks.render_page(text, uri, repo_url, root)
        result.problems += [
            f"Doc file '{uri}' contains a link '{dest}', but its target is not in the repository." for dest in missing
        ]
        if defined:
            rendered = rendered.rstrip("\n") + "\n\n" + defined + "\n"
        result.files[f"{DOCS}/{uri}"] = rendered.encode()
    return result


# the front matter of the home page: its navigation sidebar would stay empty (the tabs hold the sections), so the
# page, its diagrams and the coverage tables take its width
HOME_FRONT_MATTER = "---\nhide:\n  - navigation\n---\n\n"


def home_page(root: Path, site: docs_scenarios.Site) -> str:
    """The home page: README.md (docs_hooks.readme_to_home) with its generated blocks (``<!-- site:coverage -->``: the
    coverage summary of docs_scenarios.home_coverage), without the navigation sidebar."""
    readme = (root / docs_hooks.README).read_text(encoding="utf-8")
    try:
        home = docs_hooks.readme_to_home(readme, {"coverage": docs_scenarios.home_coverage(site)})
    except ValueError as exc:
        raise SiteError(str(exc)) from None
    return HOME_FRONT_MATTER + home


def write(staging: Path, files: Mapping[str, bytes]) -> list[str]:
    """Make ``staging`` hold exactly ``files`` (the content of the files that differ written, the other staged pages
    and theme files removed; Zensical's cache and site kept); the paths that changed."""
    changed = []
    for name, content in files.items():
        path = staging / name
        if path.is_file() and path.read_bytes() == content:
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        changed.append(name)
    for directory in (staging / DOCS, staging / STAGED_THEME):
        for path in sorted(directory.rglob("*"), reverse=True) if directory.is_dir() else []:
            name = path.relative_to(staging).as_posix()
            if path.is_file() and name not in files:
                path.unlink()
                changed.append(name)
            elif path.is_dir() and not any(path.iterdir()):
                path.rmdir()
    return changed


def prepare(
    root: Path, *, strict: bool, staging: Path | None = None, slugify: docs_scenarios.Slugify | None = None
) -> Path:
    """Stage the site into ``staging`` (default root/.docs-site); its configuration (SystemExit 1 on problems with
    ``strict``, nothing written)."""
    staging = staging or root / STAGING
    result = stage(root, slugify)
    for problem in result.problems:
        log.warning("%s", problem)
    if result.problems and strict:
        raise SystemExit(f"{len(result.problems)} problem(s) while staging the site (--strict)")
    write(staging, result.files)
    return staging / CONFIG


def zensical(*args: str) -> list[str]:
    """The Zensical command next to this interpreter (the docs group's), else the one on PATH."""
    local = Path(sys.executable).parent / "zensical"
    found = str(local) if local.exists() else shutil.which("zensical")
    if found is None:
        raise SystemExit("zensical is not installed: poetry install --with docs")
    return [found, *args]


def signature(root: Path, watched: Sequence[str] = WATCHED) -> tuple[tuple[str, int, int], ...]:
    """Path, size and mtime of every watched file (a change of any of them changes the signature)."""

    def files() -> Iterator[Path]:
        for name in watched:
            path = root / name
            yield from (item for item in path.rglob("*") if item.is_file()) if path.is_dir() else [path]

    return tuple(
        sorted(
            (item.relative_to(root).as_posix(), stat.st_size, stat.st_mtime_ns)
            for item in files()
            if "__pycache__" not in item.parts and item.exists() and (stat := item.stat())
        )
    )


def serve(root: Path, *, strict: bool, sleep: Callable[[float], None] = time.sleep) -> int:
    """Stage, run ``zensical serve`` and stage again on every change of the watched sources until it stops."""
    config = prepare(root, strict=strict)
    process = subprocess.Popen(zensical("serve", "-f", str(config)))
    seen = signature(root)
    try:
        while process.poll() is None:
            sleep(POLL_INTERVAL)
            current = signature(root)
            if current != seen:
                seen = current
                try:
                    result = stage(root)
                except SiteError as exc:
                    log.error("%s", exc)
                    continue
                for problem in result.problems:
                    log.warning("%s", problem)
                changed = write(root / STAGING, result.files)
                log.info("staged again: %d file(s) changed", len(changed))
    except KeyboardInterrupt:
        process.terminate()
    return process.wait()


def main(argv: Sequence[str] | None = None) -> int:
    """``build`` or ``serve`` (module docstring)."""
    parser = argparse.ArgumentParser(prog="docs_site.py", description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("build", "serve", "stage"))
    parser.add_argument("--strict", action="store_true", help="fail on staging problems and Zensical warnings")
    options = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        if options.command == "serve":
            return serve(ROOT, strict=options.strict)
        config = prepare(ROOT, strict=options.strict)
    except SiteError as exc:
        raise SystemExit(str(exc)) from None
    if options.command == "stage":
        return 0
    command = zensical("build", "--clean", "-f", str(config), *(["--strict"] if options.strict else []))
    code = subprocess.run(command, check=False).returncode
    if code == 0:
        publish(ROOT)
    return code


def publish(root: Path) -> None:
    """Replace site/ by the site Zensical built in .docs-site/site/."""
    built, site = root / STAGING / SITE, root / SITE
    if site.is_symlink() or site.is_file():
        site.unlink()
    elif site.exists():
        shutil.rmtree(site)
    shutil.copytree(built, site)
    log.info("site/: %d page(s)", sum(1 for _ in site.rglob("*.html")))


if __name__ == "__main__":
    raise SystemExit(main())
