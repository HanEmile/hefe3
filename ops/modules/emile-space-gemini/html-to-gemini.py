#!/usr/bin/env python3
"""Convert the generated emile.space HTML pages to a static Gemini capsule."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import tempfile
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit, urlunsplit


LOCAL_HOSTS = {"emile.space", "www.emile.space", "medano.emile.space"}
IMAGE_EXTENSIONS = {".avif", ".gif", ".jpeg", ".jpg", ".png", ".svg", ".webp"}
VOID_ELEMENTS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
SKIPPED_ELEMENTS = {
    "script", "style", "noscript", "template", "iframe", "svg", "canvas",
    "form", "select", "textarea", "button",
}
BLOCK_ELEMENTS = {
    "address", "article", "aside", "blockquote", "details", "dialog", "div",
    "dl", "fieldset", "figcaption", "figure", "footer", "header", "h1", "h2",
    "h3", "h4", "h5", "h6", "hr", "li", "main", "nav", "ol", "p", "pre",
    "section", "summary", "table", "tbody", "td", "tfoot", "th", "thead", "tr",
    "ul",
}


@dataclass
class Node:
    tag: str
    attrs: dict[str, str] = field(default_factory=dict)
    children: list["Node | str"] = field(default_factory=list)


class DocumentParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.root = Node("document")
        self.stack = [self.root]

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        node = Node(tag, {key: value or "" for key, value in attrs})
        self.stack[-1].children.append(node)
        if tag not in VOID_ELEMENTS:
            self.stack.append(node)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.stack[-1].children.append(
            Node(tag, {key: value or "" for key, value in attrs})
        )

    def handle_endtag(self, tag: str) -> None:
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data: str) -> None:
        self.stack[-1].children.append(data)


def walk(node: Node):
    for child in node.children:
        if isinstance(child, Node):
            yield child
            yield from walk(child)


def visible_text(node: Node, raw: bool = False, exclude_lists: bool = False) -> str:
    parts: list[str] = []

    def collect(item: Node | str) -> None:
        if isinstance(item, str):
            parts.append(item)
            return
        if item.tag in SKIPPED_ELEMENTS:
            return
        if exclude_lists and item.tag in {"ul", "ol"}:
            return
        if item.tag == "br":
            parts.append("\n" if raw else " ")
            return
        if item.tag == "img" and not any(
            isinstance(child, str) and child.strip() for child in item.children
        ):
            parts.append(item.attrs.get("alt", ""))
            return
        for child in item.children:
            collect(child)

    collect(node)
    text = "".join(parts)
    return text if raw else " ".join(text.split())


def clean_plain_line(line: str) -> str:
    """Keep text from accidentally becoming Gemini link/preformat syntax."""
    if line.startswith(("=>", "```")):
        return " " + line
    return line


def normalise_blank_lines(lines: list[str]) -> list[str]:
    result: list[str] = []
    for line in lines:
        line = line.rstrip()
        if line:
            result.append(line)
        elif result and result[-1]:
            result.append("")
    while result and not result[-1]:
        result.pop()
    return result


class GeminiRenderer:
    def __init__(
        self,
        current_page: str,
        routes: set[str],
        hostname: str,
        main_assets: set[str] | None = None,
        remote_images: set[str] | None = None,
    ) -> None:
        self.current_page = current_page
        self.routes = routes
        self.hostname = hostname
        self.main_assets = main_assets or set()
        self.remote_images = remote_images or set()
        self.gemini_links: list[str] = []
        self.asset_links: list[str] = []
        self.assets_used: set[tuple[str, str]] = set()

    def internal_url(self, url: str) -> tuple[bool, str]:
        parts = urlsplit(url)
        if parts.scheme in {"http", "https"} and parts.hostname in LOCAL_HOSTS:
            return True, parts.path
        return not parts.scheme and not parts.netloc, parts.path

    def is_page_route(self, path: str) -> bool:
        route = unquote(path.strip("/"))
        if route.endswith(".html"):
            route = route[:-5]
        if route == "index":
            route = ""
        return route in self.routes and not route.startswith(".")

    def local_asset_link(
        self,
        kind: str,
        relative: str,
        public_path: str,
        query: str,
        fragment: str,
    ) -> str:
        self.assets_used.add((kind, relative))
        target = f"gemini://{self.hostname}/{quote(public_path, safe='/%@-._~!$&\'()*+,;=:')}"
        if query:
            target += "?" + query
        if fragment:
            target += "#" + fragment
        self.asset_links.append(target)
        return target

    def normalise_link(self, href: str, base_url: str, from_image: bool = False) -> str | None:
        href = href.strip()
        if not href or href.lower().startswith(("javascript:", "data:")):
            return None
        absolute = urljoin(base_url, href)
        parts = urlsplit(absolute)
        if parts.scheme not in {"http", "https", "gemini", "mailto", "gopher"}:
            return None

        is_local, path = self.internal_url(absolute)
        query = quote(parts.query, safe="%=&+;,:@/?$-_.!~*'()")
        fragment = parts.fragment
        if fragment.startswith(":~:text="):
            fragment = ""
        fragment = quote(fragment, safe="%=&+;,:@/?$-_.!~*'()")
        if is_local and self.is_page_route(path):
            route = unquote(path.strip("/"))
            if route.endswith(".html"):
                route = route[:-5]
            if route == "index":
                route = ""
            route = quote(route, safe="@-._~!$&'()*+,;=")
            target = f"gemini://{self.hostname}/" + (f"{route}/" if route else "")
            if query:
                target += "?" + query
            if fragment:
                target += "#" + fragment
            self.gemini_links.append(target)
            return target

        relative = unquote(path).lstrip("/")
        if from_image and parts.hostname == "img.emile.space" and relative in self.remote_images:
            return self.local_asset_link("remote", relative, f"img/{relative}", query, fragment)
        if is_local and relative in self.main_assets:
            return self.local_asset_link("main", relative, relative, query, fragment)

        # Downloads, missing assets, and old URLs that only exist as HTTP redirects stay
        # on the web instead of becoming dead links in the capsule.
        scheme = "https" if is_local and parts.scheme in {"http", "https"} else parts.scheme
        netloc = self.hostname if is_local and parts.netloc else parts.netloc
        path = quote(path, safe="/%@-._~!$&'()*+,;=")
        return urlunsplit((scheme, netloc, path, query, fragment))

    def links(self, node: Node, base_url: str, heading: bool = False) -> list[tuple[str, str]]:
        result: list[tuple[str, str]] = []
        seen: set[tuple[str, str]] = set()

        def add(url: str | None, label: str) -> None:
            if not url:
                return
            label = " ".join(label.split()) or url
            item = (url, label)
            if item not in seen:
                seen.add(item)
                result.append(item)

        def collect(item: Node) -> None:
            if item.tag in SKIPPED_ELEMENTS:
                return
            # A list item owns its inline links, not the links in nested lists.
            if item is not node and item.tag in {"ul", "ol"}:
                return
            if item.tag == "a" and item.attrs.get("href"):
                href = item.attrs["href"]
                if not (heading and href.startswith("#")):
                    add(self.normalise_link(href, base_url), visible_text(item))
                # Gallery anchors usually point at multi-megabyte originals.
                # Keep that download on HTTPS, but mirror the embedded preview
                # so the image itself is directly viewable in the capsule.
                for child in item.children:
                    if isinstance(child, Node) and child.tag != "a":
                        collect(child)
                return
            if item.tag == "img" and item.attrs.get("src"):
                add(
                    self.normalise_link(item.attrs["src"], base_url, from_image=True),
                    item.attrs.get("alt") or "image preview",
                )
                return
            for child in item.children:
                if isinstance(child, Node):
                    collect(child)

        collect(node)
        return result

    def emit_links(self, lines: list[str], node: Node, base_url: str, heading: bool = False) -> None:
        for url, label in self.links(node, base_url, heading):
            lines.extend(["", f"=> {url} {label}"])

    def render_inline_block(
        self,
        lines: list[str],
        node: Node,
        base_url: str,
        prefix: str = "",
        heading: bool = False,
    ) -> None:
        text = visible_text(node, exclude_lists=True)
        if text:
            lines.append(prefix + clean_plain_line(text))
        self.emit_links(lines, node, base_url, heading)

    def render_pre(self, lines: list[str], node: Node) -> None:
        text = visible_text(node, raw=True).strip("\n")
        lines.extend(["", "```"])
        for line in text.splitlines():
            # Literal code is allowed to contain markup and ${expressions}; only
            # protect Gemini's preformat delimiter itself.
            lines.append(" " + line if line.startswith("```") else line.rstrip())
        lines.extend(["```", ""])

    def render_list(self, lines: list[str], node: Node, base_url: str) -> None:
        for child in node.children:
            if isinstance(child, Node) and child.tag == "li":
                text = visible_text(child, exclude_lists=True)
                links = self.links(child, base_url)
                if len(links) == 1:
                    # A single-link list item already has its link text; do not
                    # repeat it as a bullet followed by a separate link line.
                    url, label = links[0]
                    lines.append(f"=> {url} {text or label}")
                else:
                    if text:
                        lines.append("* " + clean_plain_line(text))
                    for url, label in links:
                        lines.extend(["", f"=> {url} {label}"])
                for nested in child.children:
                    if isinstance(nested, Node) and nested.tag in {"ul", "ol"}:
                        self.render_list(lines, nested, base_url)
        lines.append("")

    def render_row(self, lines: list[str], row: Node, base_url: str) -> None:
        cells = [cell for cell in row.children
                 if isinstance(cell, Node) and cell.tag in {"td", "th"}]
        texts = [visible_text(cell) for cell in cells]
        if not any(texts):
            return

        # Query generators mark grouping rows (year-group, tag-group, ...).
        # These are section headings in a capsule, not one-link list items.
        if any(re.search(r"(?:^|\s)\S*-group(?:\s|$)", cell.attrs.get("class", ""))
               for cell in cells):
            lines.extend([f"## {' '.join(texts)}", ""])
            return

        # Drop table headers: the linked rows below carry their own context.
        if cells and all(cell.tag == "th" for cell in cells):
            return

        title_cell = next((cell for cell in cells
                           if "col-title" in cell.attrs.get("class", "").split()), None)
        if title_cell is None:
            title_cell = next((cell for cell in cells
                               if any(item.tag == "a" for item in walk(cell))), None)
        date_text = next((visible_text(cell) for cell in cells
                          if "col-date" in cell.attrs.get("class", "").split()), None)

        row_links = self.links(title_cell, base_url) if title_cell is not None else []
        if row_links:
            # Gemini links cannot be inline. Emit one useful link per row and
            # put the complete row (especially YYYY-MM-DD) in its label instead
            # of publishing every component of a date as separate links.
            title_text = visible_text(title_cell)
            if date_text:
                label = f"{date_text} — {title_text}"
            else:
                label = " | ".join(texts)
            url, _ = row_links[0]
            lines.append(f"=> {url} {label}")
        else:
            lines.append("* " + " | ".join(texts))

    def render_table(self, lines: list[str], table: Node, base_url: str) -> None:
        current_year = None
        for row in walk(table):
            if row.tag != "tr":
                continue
            cells = [cell for cell in row.children
                     if isinstance(cell, Node) and cell.tag in {"td", "th"}]
            is_group = any(re.search(r"(?:^|\s)\S*-group(?:\s|$)",
                                     cell.attrs.get("class", "")) for cell in cells)
            if is_group:
                group = " ".join(visible_text(cell) for cell in cells)
                current_year = group if re.fullmatch(r"\d{4}", group) else None
            else:
                date_text = next((visible_text(cell) for cell in cells
                                  if "col-date" in cell.attrs.get("class", "").split()), "")
                match = re.match(r"(\d{4})-\d{2}-\d{2}", date_text)
                if match and match.group(1) != current_year:
                    current_year = match.group(1)
                    lines.extend([f"## {current_year}", ""])
            self.render_row(lines, row, base_url)
        lines.append("")

    def render_node(self, lines: list[str], node: Node, base_url: str) -> None:
        if node.tag in SKIPPED_ELEMENTS:
            return
        if node.tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            level = min(int(node.tag[1]), 3)
            self.render_inline_block(lines, node, base_url, "#" * level + " ", heading=True)
            lines.append("")
        elif node.tag == "pre":
            self.render_pre(lines, node)
        elif node.tag in {"ul", "ol"}:
            self.render_list(lines, node, base_url)
        elif node.tag == "table":
            self.render_table(lines, node, base_url)
        elif node.tag == "li":
            self.render_inline_block(lines, node, base_url, "* ")
        elif node.tag == "blockquote":
            self.render_inline_block(lines, node, base_url, "> ")
            lines.append("")
        elif node.tag == "hr":
            lines.append("")
        elif node.tag == "tr":
            self.render_row(lines, node, base_url)
        elif node.tag in {"p", "summary", "figcaption", "dt", "dd"} or not any(
            isinstance(child, Node) and child.tag in BLOCK_ELEMENTS for child in node.children
        ):
            self.render_inline_block(lines, node, base_url)
            if node.tag in BLOCK_ELEMENTS:
                lines.append("")
        else:
            for child in node.children:
                if isinstance(child, Node):
                    self.render_node(lines, child, base_url)
                elif child.strip():
                    lines.append(clean_plain_line(" ".join(child.split())))

    def render(self, html: str) -> str:
        parser = DocumentParser()
        parser.feed(html)
        parser.close()
        main = next((node for node in walk(parser.root) if node.tag == "main"), None)
        if main is None:
            raise ValueError(f"{self.current_page}: no <main> element")

        base_url = f"https://{self.hostname}/" + ("" if self.current_page == "index" else self.current_page)
        lines: list[str] = []
        self.render_node(lines, main, base_url)
        result = "\n".join(normalise_blank_lines(lines)) + "\n"
        if not any(line and not line.startswith("```") for line in result.splitlines()):
            raise ValueError(f"{self.current_page}: conversion produced no visible content")
        return result


def output_path(destination: Path, route: str) -> Path:
    if not route:
        return destination / "index.gmi"
    return destination / route / "index.gmi"


def public_images(root: Path) -> set[str]:
    assets: set[str] = set()
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        relative = path.relative_to(root)
        if not any(part.startswith(".") for part in relative.parts):
            assets.add(relative.as_posix())
    return assets


def convert_site(
    source: Path,
    destination: Path,
    hostname: str,
    image_source: Path | None = None,
    previous: Path | None = None,
) -> int:
    if not source.is_dir():
        raise ValueError(f"HTML source directory does not exist: {source}")
    if image_source is not None and not image_source.is_dir():
        raise ValueError(f"image source directory does not exist: {image_source}")
    pages = sorted(path for path in source.glob("*.html") if not path.name.startswith("."))
    if not pages:
        raise ValueError(f"no public HTML pages found in {source}")

    routes = {"" if path.stem == "index" else path.stem for path in pages}
    main_assets = public_images(source)
    remote_images = public_images(image_source) if image_source is not None else set()
    destination.mkdir(parents=True, exist_ok=True)
    if any(destination.iterdir()):
        raise ValueError(f"destination must be empty: {destination}")

    all_gemini_links: list[tuple[str, str]] = []
    all_asset_links: list[tuple[str, str]] = []
    assets_used: set[tuple[str, str]] = set()
    for page in pages:
        route = "" if page.stem == "index" else page.stem
        renderer = GeminiRenderer(page.stem, routes, hostname, main_assets, remote_images)
        rendered = renderer.render(page.read_text(encoding="utf-8"))
        target = output_path(destination, route)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(rendered, encoding="utf-8")
        all_gemini_links.extend((page.name, link) for link in renderer.gemini_links)
        all_asset_links.extend((page.name, link) for link in renderer.asset_links)
        assets_used.update(renderer.assets_used)

    # Copy only referenced public images. In particular, do not duplicate the
    # entire 19 GiB img.emile.space library when a capsule uses a small subset.
    for kind, relative in sorted(assets_used):
        origin = source if kind == "main" else image_source
        if origin is None:
            raise ValueError(f"no image source for {kind}:{relative}")
        public_path = Path("img") / relative if kind == "remote" else Path(relative)
        target = destination / public_path
        target.parent.mkdir(parents=True, exist_ok=True)
        previous_asset = previous / public_path if previous is not None else None
        if kind == "remote" and previous_asset is not None and previous_asset.is_file():
            # Remote filenames are content-hashed and immutable. Reuse them
            # instead of pulling the same preview from NFS on every refresh.
            os.link(previous_asset, target)
        else:
            try:
                os.link(origin / relative, target)
            except OSError:
                shutil.copyfile(origin / relative, target)
        target.chmod(0o644)

    # Validate the complete capsule rather than merely checking that conversion
    # exited successfully. Every internal Gemini link must have a generated page.
    for page, link in all_gemini_links:
        route = unquote(urlsplit(link).path.strip("/"))
        if route not in routes:
            raise ValueError(f"{page}: dead internal Gemini link {link}")
    for page, link in all_asset_links:
        relative = unquote(urlsplit(link).path).lstrip("/")
        if not (destination / relative).is_file():
            raise ValueError(f"{page}: missing local image {link}")

    # A missing HTML shell is an easy mistake to make with string-based
    # converters. These exact structural tags must never reach a capsule.
    shell_pattern = re.compile(r"<!DOCTYPE html>|<html(?:\s|>)|</?(?:main|nav|footer|body)(?:\s|>)")
    for page in destination.rglob("*.gmi"):
        in_pre = False
        for number, line in enumerate(page.read_text(encoding="utf-8").splitlines(), 1):
            if line.startswith("```"):
                in_pre = not in_pre
                continue
            if not in_pre and shell_pattern.search(line):
                raise ValueError(f"{page}:{number}: unconverted HTML shell: {line}")

    print(f"html-to-gemini: mirrored {len(assets_used)} referenced images", file=sys.stderr)
    return len(pages)


def publish(
    source: Path,
    destination: Path,
    hostname: str,
    image_source: Path | None = None,
) -> int:
    """Build beside the capsule and atomically swap its symlink into place."""
    parent = destination.parent.resolve()
    parent.mkdir(parents=True, exist_ok=True)
    # Canonicalising both sides also handles macOS's /var -> /private/var alias.
    destination = parent / destination.name
    if destination.exists() and not destination.is_symlink():
        raise ValueError(f"refusing to replace non-symlink capsule: {destination}")

    previous = destination.resolve() if destination.is_symlink() else None
    staging = Path(tempfile.mkdtemp(prefix=f".{destination.name}.new-", dir=parent))
    link = parent / f".{destination.name}.link-{os.getpid()}"
    published = False
    try:
        count = convert_site(source, staging, hostname, image_source, previous)
        # mkdtemp is 0700; Agate's dynamic user must be able to traverse it.
        staging.chmod(0o755)
        os.symlink(staging.name, link)
        os.replace(link, destination)
        published = True
        # Keep the previous generation so requests that resolved its symlink
        # just before the swap can still open their files. Older generations
        # have already survived a complete publication interval.
        for candidate in parent.glob(f".{destination.name}.new-*"):
            if candidate not in {staging, previous}:
                shutil.rmtree(candidate, ignore_errors=True)
        return count
    finally:
        if link.is_symlink():
            link.unlink()
        if not published and staging.exists():
            shutil.rmtree(staging)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="directory containing generated HTML")
    parser.add_argument("destination", type=Path, help="Gemini content directory or symlink")
    parser.add_argument("--hostname", default="emile.space")
    parser.add_argument("--publish", action="store_true", help="atomically publish a symlinked capsule")
    parser.add_argument("--image-source", type=Path, help="optional img.emile.space asset directory")
    args = parser.parse_args()
    try:
        operation = publish if args.publish else convert_site
        count = operation(args.source, args.destination, args.hostname, args.image_source)
    except (OSError, UnicodeError, ValueError) as error:
        print(f"html-to-gemini: {error}", file=sys.stderr)
        return 1
    print(f"html-to-gemini: converted {count} pages for gemini://{args.hostname}/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
