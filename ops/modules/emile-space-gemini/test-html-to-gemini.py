#!/usr/bin/env python3
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).with_name("html-to-gemini.py")
SPEC = importlib.util.spec_from_file_location("html_to_gemini", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class RenderTests(unittest.TestCase):
    def render(self, body: str, routes={"index", "about", "other"}) -> str:
        return MODULE.GeminiRenderer("index", set(routes), "emile.space").render(
            f"<!DOCTYPE html><html><body><nav>not in capsule</nav>{body}</body></html>"
        )

    def test_structure_links_and_scripts(self):
        output = self.render(
            """<main><h1 id='title'><a href='#title'>Title</a></h1>
            <script>throw new Error('do not publish')</script>
            <p>Hello &amp; welcome. <a href='/about'>About us</a></p>
            <p><a href='https://example.com/a b'>Elsewhere</a></p>
            <p><a href='/old-tree'>Old redirect</a></p></main>"""
        )
        self.assertIn("# Title\n", output)
        self.assertIn("Hello & welcome. About us", output)
        self.assertIn("=> gemini://emile.space/about/ About us", output)
        self.assertIn("=> https://example.com/a%20b Elsewhere", output)
        self.assertIn("=> https://emile.space/old-tree Old redirect", output)
        self.assertNotIn("do not publish", output)
        self.assertNotIn("not in capsule", output)
        self.assertNotIn("#title", output)

    def test_query_and_fragment_whitespace_cannot_break_links(self):
        output = self.render(
            """<main><p><a href='/about?q=hello world#some fragment'>About</a></p>
            <p><a href='https://example.com/search?q=hello world#some fragment'>Web</a></p></main>"""
        )
        self.assertIn(
            "=> gemini://emile.space/about/?q=hello%20world#some%20fragment About",
            output,
        )
        self.assertIn(
            "=> https://example.com/search?q=hello%20world#some%20fragment Web",
            output,
        )
        self.assertTrue(all("hello world" not in line for line in output.splitlines() if line.startswith("=> ")))

    def test_lists_images_and_clean_routes(self):
        output = self.render(
            """<main><ul><li>One</li><li><a href='./other.html'>Two</a><ul>
            <li>Nested</li></ul></li></ul><img src='/picture one.png' alt='A picture'></main>"""
        )
        self.assertIn("* One", output)
        self.assertNotIn("* Two", output)
        self.assertIn("* Nested", output)
        self.assertIn("=> gemini://emile.space/other/ Two", output)
        self.assertIn("=> https://emile.space/picture%20one.png A picture", output)

    def test_local_and_remote_images_use_capsule_urls(self):
        renderer = MODULE.GeminiRenderer(
            "index",
            {"index"},
            "emile.space",
            main_assets={"picture one.png"},
            remote_images={"trip/photo.webp"},
        )
        output = renderer.render(
            """<main><img src='/picture one.png' alt='Local'>
            <img src='https://img.emile.space/trip/photo.webp' alt='Remote'>
            </main>"""
        )
        self.assertIn("=> gemini://emile.space/picture%20one.png Local", output)
        self.assertIn("=> gemini://emile.space/img/trip/photo.webp Remote", output)
        self.assertIn(("main", "picture one.png"), renderer.assets_used)
        self.assertIn(("remote", "trip/photo.webp"), renderer.assets_used)

    def test_gallery_original_stays_remote_but_preview_is_local(self):
        renderer = MODULE.GeminiRenderer(
            "index",
            {"index"},
            "emile.space",
            remote_images={"trip/original.jpeg", "trip/preview.webp"},
        )
        output = renderer.render(
            """<main><a href='https://img.emile.space/trip/original.jpeg'>
            <img src='https://img.emile.space/trip/preview.webp' alt='A trip preview'>
            </a></main>"""
        )
        self.assertIn("=> https://img.emile.space/trip/original.jpeg A trip preview", output)
        self.assertIn("=> gemini://emile.space/img/trip/preview.webp A trip preview", output)
        self.assertEqual(renderer.assets_used, {("remote", "trip/preview.webp")})

    def test_preformatted_code_is_literal_but_delimiter_is_safe(self):
        output = self.render(
            "<main><pre><code>if (a &lt; b) {\n  value = \"${name}\";\n```\n}</code></pre></main>"
        )
        self.assertIn('value = "${name}";', output)
        self.assertIn("if (a < b) {", output)
        self.assertIn("\n ```\n", output)
        self.assertEqual(output.count("\n```\n"), 1)

    def test_tables_and_quotes(self):
        output = self.render(
            """<main><table><tr><th>Page</th><th>Hits</th></tr>
            <tr><td><a href='/about'>About</a></td><td>3</td></tr></table>
            <blockquote><p>A quotation</p></blockquote></main>"""
        )
        self.assertNotIn("* Page | Hits", output)
        self.assertNotIn("* About | 3", output)
        self.assertIn("=> gemini://emile.space/about/ About | 3", output)
        self.assertIn("> A quotation", output)

    def test_query_table_has_group_headings_and_one_link_per_event(self):
        output = self.render(
            """<main><table><tr><th>Title</th><th>Date</th></tr>
            <tr><td colspan='2' class='year-group'><a href='/other'>2026</a></td></tr>
            <tr><td class='col-title'><a href='/about'>Asia 2026</a></td>
            <td class='col-date'><a href='/other'>2026</a>-<a href='/other'>11</a>-<a href='/other'>22</a></td></tr>
            </table></main>""",
            routes={"index", "about", "other"},
        )
        self.assertIn("## 2026", output)
        self.assertIn("=> gemini://emile.space/about/ 2026-11-22 — Asia 2026", output)
        self.assertNotIn("* Title | Date", output)
        self.assertNotIn("=> gemini://emile.space/other/ 11", output)
        self.assertNotIn("=> gemini://emile.space/other/ 22", output)

    def test_date_rows_gain_year_headings_when_source_has_no_groups(self):
        output = self.render(
            """<main><table>
            <tr><td class='col-title'><a href='/about'>First</a></td>
            <td class='col-date'>2021-04-03</td></tr>
            <tr><td class='col-title'><a href='/other'>Second</a></td>
            <td class='col-date'>2020-02-28</td></tr>
            </table></main>"""
        )
        self.assertIn("## 2021", output)
        self.assertIn("## 2020", output)
        self.assertIn("=> gemini://emile.space/about/ 2021-04-03 — First", output)
        self.assertIn("=> gemini://emile.space/other/ 2020-02-28 — Second", output)

    def test_missing_main_fails(self):
        with self.assertRaisesRegex(ValueError, "no <main>"):
            MODULE.GeminiRenderer("bad", {"bad"}, "emile.space").render("<p>bad</p>")


class SiteTests(unittest.TestCase):
    def test_convert_all_public_pages_and_reject_second_conversion(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "html"
            output = root / "capsule"
            source.mkdir()
            (source / "index.html").write_text(
                "<main><h1>Home</h1><a href='/about'>About</a></main>", encoding="utf-8"
            )
            (source / "about.html").write_text("<main><h1>About</h1></main>", encoding="utf-8")
            (source / ".secret.html").write_text("<main>secret</main>", encoding="utf-8")
            self.assertEqual(MODULE.convert_site(source, output, "emile.space"), 2)
            self.assertTrue((output / "index.gmi").is_file())
            self.assertTrue((output / "about" / "index.gmi").is_file())
            self.assertFalse((output / ".secret").exists())
            with self.assertRaisesRegex(ValueError, "must be empty"):
                MODULE.convert_site(source, output, "emile.space")

    def test_only_referenced_images_are_mirrored_and_validated(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "html"
            images = root / "remote-images"
            output = root / "capsule"
            source.mkdir()
            images.mkdir()
            (source / "index.html").write_text(
                """<main><img src='/local.png' alt='Local'>
                <img src='https://img.emile.space/remote.webp' alt='Remote'>
                </main>""",
                encoding="utf-8",
            )
            (source / "local.png").write_bytes(b"local image")
            (source / "unused.png").write_bytes(b"unused")
            (images / "remote.webp").write_bytes(b"remote image")
            (images / "unused.webp").write_bytes(b"unused")
            self.assertEqual(MODULE.convert_site(source, output, "emile.space", images), 1)
            self.assertEqual((output / "local.png").read_bytes(), b"local image")
            self.assertEqual((output / "img" / "remote.webp").read_bytes(), b"remote image")
            self.assertTrue((output / "local.png").samefile(source / "local.png"))
            self.assertTrue((output / "img" / "remote.webp").samefile(images / "remote.webp"))
            self.assertFalse((output / "unused.png").exists())
            self.assertFalse((output / "img" / "unused.webp").exists())
            rendered = (output / "index.gmi").read_text()
            self.assertIn("=> gemini://emile.space/local.png Local", rendered)
            self.assertIn("=> gemini://emile.space/img/remote.webp Remote", rendered)

            refreshed = root / "capsule-2"
            MODULE.convert_site(source, refreshed, "emile.space", images, previous=output)
            self.assertTrue(
                (refreshed / "img" / "remote.webp").samefile(output / "img" / "remote.webp")
            )

    def test_publish_is_readable_and_replaces_old_capsule(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "html"
            capsule = root / "content"
            source.mkdir()
            page = source / "index.html"
            page.write_text("<main><h1>Version one</h1></main>", encoding="utf-8")
            self.assertEqual(MODULE.publish(source, capsule, "emile.space"), 1)
            self.assertTrue(capsule.is_symlink())
            self.assertEqual(capsule.resolve().stat().st_mode & 0o777, 0o755)
            self.assertIn("Version one", (capsule / "index.gmi").read_text())

            page.write_text("<main><h1>Version two</h1></main>", encoding="utf-8")
            self.assertEqual(MODULE.publish(source, capsule, "emile.space"), 1)
            self.assertIn("Version two", (capsule / "index.gmi").read_text())
            self.assertNotIn("Version one", (capsule / "index.gmi").read_text())
            # Keep the previous generation for in-flight Agate requests.
            self.assertEqual(len(list(root.glob(".content.new-*"))), 2)

            page.write_text("<main><h1>Version three</h1></main>", encoding="utf-8")
            MODULE.publish(source, capsule, "emile.space")
            self.assertEqual(len(list(root.glob(".content.new-*"))), 2)

    def test_cli_and_grep_have_no_html_shell_to_find(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            source = root / "html"
            output = root / "capsule"
            source.mkdir()
            (source / "index.html").write_text(
                "<!DOCTYPE html><html><body><main><h1>Home</h1><p>Ready</p></main></body></html>",
                encoding="utf-8",
            )
            subprocess.run(
                [sys.executable, str(SCRIPT), str(source), str(output)], check=True,
                capture_output=True, text=True,
            )
            matches = subprocess.run(
                ["grep", "-RInE", "<!DOCTYPE html>|<html|</main>|<script", str(output)],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(matches.returncode, 1, matches.stdout)


if __name__ == "__main__":
    unittest.main()
