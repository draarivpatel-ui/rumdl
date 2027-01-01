#!/usr/bin/env python3
"""Differential semantic harness for the rumdl formatter proof branch.

This script is temporary proof tooling. It compares released rumdl output with
independent renderers; it is not part of the repair.
"""

import argparse
import difflib
import hashlib
import html as html_module
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import cmarkgfm
from bs4 import BeautifulSoup, NavigableString, Tag

try:
    import markdown as python_markdown
except Exception:  # pragma: no cover - the artifact records the fallback
    python_markdown = None

SEED = 20270101

FLAVORS = {
    "default",
    "standard",
    "gfm",
    "mkdocs",
    "mdx",
    "quarto",
    "pandoc",
    "obsidian",
    "kramdown",
    "azure_devops",
    "myst",
    "hugo",
    "mdg",
    "gh-aw",
}

# Real public documentation files. Failures are recorded, not fatal; branches move,
# so the harness keeps more candidates than it needs and uses the first successes.
REAL_SOURCES = [
    ("nodejs-node-readme", "https://raw.githubusercontent.com/nodejs/node/master/README.md"),
    ("microsoft-vscode-readme", "https://raw.githubusercontent.com/microsoft/vscode/main/README.md"),
    ("facebook-react-readme", "https://raw.githubusercontent.com/facebook/react/main/README.md"),
    ("vuejs-core-readme", "https://raw.githubusercontent.com/vuejs/core/main/README.md"),
    ("angular-angular-readme", "https://raw.githubusercontent.com/angular/angular/main/README.md"),
    ("sveltejs-svelte-readme", "https://raw.githubusercontent.com/sveltejs/svelte/main/README.md"),
    ("kubernetes-kubernetes-readme", "https://raw.githubusercontent.com/kubernetes/kubernetes/master/README.md"),
    ("moby-moby-readme", "https://raw.githubusercontent.com/moby/moby/master/README.md"),
    ("golang-go-readme", "https://raw.githubusercontent.com/golang/go/master/README.md"),
    ("rust-lang-rust-readme", "https://raw.githubusercontent.com/rust-lang/rust/master/README.md"),
    ("numpy-numpy-readme", "https://raw.githubusercontent.com/numpy/numpy/main/README.md"),
    ("pandas-dev-pandas-readme", "https://raw.githubusercontent.com/pandas-dev/pandas/main/README.md"),
    ("matplotlib-matplotlib-readme", "https://raw.githubusercontent.com/matplotlib/matplotlib/main/README.md"),
    ("scikit-learn-readme", "https://raw.githubusercontent.com/scikit-learn/scikit-learn/main/README.md"),
    ("pytorch-pytorch-readme", "https://raw.githubusercontent.com/pytorch/pytorch/main/README.md"),
    ("tensorflow-tensorflow-readme", "https://raw.githubusercontent.com/tensorflow/tensorflow/master/README.md"),
    ("huggingface-transformers-readme", "https://raw.githubusercontent.com/huggingface/transformers/main/README.md"),
    ("langchain-readme", "https://raw.githubusercontent.com/langchain-ai/langchain/master/README.md"),
    ("openai-openai-python-readme", "https://raw.githubusercontent.com/openai/openai-python/main/README.md"),
    ("git-git-readme", "https://raw.githubusercontent.com/git/git/master/README.md"),
    ("neovim-neovim-readme", "https://raw.githubusercontent.com/neovim/neovim/master/README.md"),
    ("ohmyzsh-readme", "https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/README.md"),
    ("powershell-readme", "https://raw.githubusercontent.com/PowerShell/PowerShell/master/README.md"),
    ("dotnet-runtime-readme", "https://raw.githubusercontent.com/dotnet/runtime/main/README.md"),
    ("microsoft-typescript-readme", "https://raw.githubusercontent.com/microsoft/TypeScript/main/README.md"),
    ("denoland-deno-readme", "https://raw.githubusercontent.com/denoland/deno/main/README.md"),
    ("oven-sh-bun-readme", "https://raw.githubusercontent.com/oven-sh/bun/main/README.md"),
    ("vitejs-vite-readme", "https://raw.githubusercontent.com/vitejs/vite/main/README.md"),
    ("webpack-webpack-readme", "https://raw.githubusercontent.com/webpack/webpack/main/README.md"),
    ("babel-babel-readme", "https://raw.githubusercontent.com/babel/babel/main/README.md"),
    ("eslint-eslint-readme", "https://raw.githubusercontent.com/eslint/eslint/main/README.md"),
    ("prettier-prettier-readme", "https://raw.githubusercontent.com/prettier/prettier/main/README.md"),
    ("tailwindcss-readme", "https://raw.githubusercontent.com/tailwindlabs/tailwindcss/main/README.md"),
    ("rails-rails-readme", "https://raw.githubusercontent.com/rails/rails/main/README.md"),
    ("ruby-ruby-readme", "https://raw.githubusercontent.com/ruby/ruby/master/README.md"),
    ("php-php-src-readme", "https://raw.githubusercontent.com/php/php-src/master/README.md"),
    ("apple-swift-readme", "https://raw.githubusercontent.com/apple/swift/main/README.md"),
    ("llvm-project-readme", "https://raw.githubusercontent.com/llvm/llvm-project/main/README.md"),
    ("redis-redis-readme", "https://raw.githubusercontent.com/redis/redis/unstable/README.md"),
    ("elastic-elasticsearch-readme", "https://raw.githubusercontent.com/elastic/elasticsearch/main/README.md"),
    ("elastic-kibana-readme", "https://raw.githubusercontent.com/elastic/kibana/main/README.md"),
    ("prometheus-prometheus-readme", "https://raw.githubusercontent.com/prometheus/prometheus/main/README.md"),
    ("grafana-grafana-readme", "https://raw.githubusercontent.com/grafana/grafana/main/README.md"),
    ("docker-compose-readme", "https://raw.githubusercontent.com/docker/compose/main/README.md"),
    ("containerd-containerd-readme", "https://raw.githubusercontent.com/containerd/containerd/main/README.md"),
    ("kubernetes-minikube-readme", "https://raw.githubusercontent.com/kubernetes/minikube/master/README.md"),
    ("istio-istio-readme", "https://raw.githubusercontent.com/istio/istio/master/README.md"),
    ("envoyproxy-envoy-readme", "https://raw.githubusercontent.com/envoyproxy/envoy/main/README.md"),
    ("hashicorp-terraform-readme", "https://raw.githubusercontent.com/hashicorp/terraform/main/README.md"),
    ("ansible-ansible-readme", "https://raw.githubusercontent.com/ansible/ansible/devel/README.md"),
    ("jenkinsci-jenkins-readme", "https://raw.githubusercontent.com/jenkinsci/jenkins/master/README.md"),
    ("gitlab-gitlab-readme", "https://raw.githubusercontent.com/gitlab-org/gitlab/master/README.md"),
    ("mkdocs-mkdocs-readme", "https://raw.githubusercontent.com/mkdocs/mkdocs/master/README.md"),
    ("mkdocs-material-readme", "https://raw.githubusercontent.com/squidfunk/mkdocs-material/master/README.md"),
    ("astral-ruff-readme", "https://raw.githubusercontent.com/astral-sh/ruff/main/README.md"),
    ("astral-uv-readme", "https://raw.githubusercontent.com/astral-sh/uv/main/README.md"),
    ("psf-black-readme", "https://raw.githubusercontent.com/psf/black/main/README.md"),
    ("encode-httpx-readme", "https://raw.githubusercontent.com/encode/httpx/master/README.md"),
    ("encode-starlette-readme", "https://raw.githubusercontent.com/encode/starlette/master/README.md"),
    ("fastapi-fastapi-readme", "https://raw.githubusercontent.com/fastapi/fastapi/master/README.md"),
    ("serde-rs-serde-readme", "https://raw.githubusercontent.com/serde-rs/serde/master/README.md"),
    ("tokio-rs-tokio-readme", "https://raw.githubusercontent.com/tokio-rs/tokio/master/README.md"),
    ("rustls-rustls-readme", "https://raw.githubusercontent.com/rustls/rustls/main/README.md"),
    ("clap-rs-clap-readme", "https://raw.githubusercontent.com/clap-rs/clap/master/README.md"),
    ("sharkdp-bat-readme", "https://raw.githubusercontent.com/sharkdp/bat/master/README.md"),
    ("burntsushi-ripgrep-readme", "https://raw.githubusercontent.com/BurntSushi/ripgrep/master/README.md"),
    ("helix-editor-helix-readme", "https://raw.githubusercontent.com/helix-editor/helix/master/README.md"),
    ("zed-industries-zed-readme", "https://raw.githubusercontent.com/zed-industries/zed/main/README.md"),
    ("rust-analyzer-readme", "https://raw.githubusercontent.com/rust-analyzer/rust-analyzer/master/README.md"),
    ("rvben-rumdl-readme", "https://raw.githubusercontent.com/rvben/rumdl/main/README.md"),
    ("rvben-rumdl-changelog", "https://raw.githubusercontent.com/rvben/rumdl/main/CHANGELOG.md"),
    ("rvben-rumdl-flavors-doc", "https://raw.githubusercontent.com/rvben/rumdl/main/docs/flavors.md"),
    ("astral-ruff-changelog", "https://raw.githubusercontent.com/astral-sh/ruff/main/CHANGELOG.md"),
    ("eslint-eslint-changelog", "https://raw.githubusercontent.com/eslint/eslint/main/CHANGELOG.md"),
    ("clap-rs-clap-changelog", "https://raw.githubusercontent.com/clap-rs/clap/master/CHANGELOG.md"),
    ("ripgrep-changelog", "https://raw.githubusercontent.com/BurntSushi/ripgrep/master/CHANGELOG.md"),
    ("sharkdp-bat-changelog", "https://raw.githubusercontent.com/sharkdp/bat/master/CHANGELOG.md"),
    ("fastapi-release-notes", "https://raw.githubusercontent.com/fastapi/fastapi/master/docs/en/docs/release-notes.md"),
    ("vitejs-vite-changelog", "https://raw.githubusercontent.com/vitejs/vite/main/packages/vite/CHANGELOG.md"),
    ("kubernetes-contributing", "https://raw.githubusercontent.com/kubernetes/community/master/contributors/guide/README.md"),
    ("microsoft-typescript-contributing", "https://raw.githubusercontent.com/microsoft/TypeScript/main/CONTRIBUTING.md"),
]

BLOCK_CONTAINERS = {
    "[document]",
    "html",
    "body",
    "main",
    "section",
    "article",
    "div",
    "ul",
    "ol",
    "li",
    "table",
    "thead",
    "tbody",
    "tr",
    "blockquote",
    "dl",
    "figure",
}
VOID_TAGS = {"br", "hr", "img", "input", "meta", "link"}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def decode_text(data: bytes) -> str:
    if data.startswith(b"\xef\xbb\xbf"):
        data = data[3:]
    return data.decode("utf-8", errors="replace")


def serialize_node(node, preserve=False, parent_block=True):
    if isinstance(node, NavigableString):
        text = str(node)
        if preserve:
            return html_module.escape(text, quote=False)
        if not text.strip() and parent_block:
            return ""
        text = re.sub(r"\s+", " ", text)
        return html_module.escape(text, quote=False)
    if not isinstance(node, Tag):
        return ""
    if node.name in ("script", "style"):
        # Raw text in these tags is still meaningful. Keep it exact.
        inner = html_module.escape(node.get_text(), quote=False)
    else:
        child_preserve = preserve or node.name in {"pre", "code", "textarea"}
        child_block = node.name in BLOCK_CONTAINERS
        inner = "".join(serialize_node(child, child_preserve, child_block) for child in node.children)
    attrs = "".join(
        f' {name}="{html_module.escape(" ".join(value) if isinstance(value, list) else str(value), quote=True)}"'
        for name, value in sorted(node.attrs.items())
    )
    if node.name in VOID_TAGS:
        return f"<{node.name}{attrs}>"
    return f"<{node.name}{attrs}>{inner}</{node.name}>"


def canonical_html(rendered: str) -> str:
    soup = BeautifulSoup(rendered, "html.parser")
    return "".join(serialize_node(child, False, True) for child in soup.contents)


def render_cmark(markdown_text: str) -> str:
    return canonical_html(cmarkgfm.github_flavored_markdown_to_html(markdown_text))


def render_python_markdown(markdown_text: str) -> str:
    if python_markdown is None:
        return ""
    extensions = [
        "extra",
        "admonition",
        "sane_lists",
        "pymdownx.details",
        "pymdownx.superfences",
        "pymdownx.tasklist",
        "pymdownx.tilde",
        "pymdownx.magiclink",
    ]
    try:
        rendered = python_markdown.markdown(markdown_text, extensions=extensions, output_format="html5")
    except Exception:
        rendered = python_markdown.markdown(markdown_text, extensions=["extra"], output_format="html5")
    return canonical_html(rendered)


def download_real_files(target: Path, limit: int):
    target.mkdir(parents=True, exist_ok=True)
    statuses = []
    used = 0
    for index, (name, url) in enumerate(REAL_SOURCES):
        if used >= limit:
            break
        request = urllib.request.Request(url, headers={"User-Agent": "rumdl-semantic-walk/1.0"})
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                data = response.read(300_001)
                status = getattr(response, "status", 200)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            statuses.append({"name": name, "url": url, "ok": False, "error": str(exc)[:160]})
            continue
        if status != 200 or len(data) < 80 or len(data) > 300_000:
            statuses.append({"name": name, "url": url, "ok": False, "error": f"status or size unsuitable: {status}, {len(data)}"})
            continue
        filename = f"real-{used:02d}-{name}.md"
        (target / filename).write_bytes(data)
        statuses.append({"name": name, "url": url, "ok": True, "bytes": len(data), "file": filename})
        used += 1
    return statuses


def front_matter(rng):
    return "---\ndescription: Generated semantic corpus\nauthors:\n  - A Test Person\ndraft: false\n---\n"


def component_nested_list_code(rng):
    return (
        "- outer item\n"
        "    - nested item with `code | pipe`\n"
        "\n"
        "        ```text\n"
        "        nested code stays literal # not a heading\n"
        "        second line\n"
        "        ```\n"
        "\n"
        "- next outer item\n"
    )


def component_table(rng):
    align = rng.choice(["| --- | --- |", "| :--- | ---: |", "| :---: | --- |"])
    return (
        "| Name | Notes |\n"
        f"{align}\n"
        "| `a|b` | ordinary cell |\n"
        "| escaped \\| pipe | **strong** cell |\n"
    )


def component_html_block(rng):
    return "<div class=\"note\">\n  <p>Raw HTML <strong>stays</strong> here.</p>\n</div>\n"


def component_footnote(rng):
    return "A sentence with a footnote reference.[^note1]\n\n[^note1]: The footnote text with `code` and [a link](https://example.com).\n"


def component_tasks(rng):
    return "- [ ] open task\n- [x] completed task\n    - [ ] nested task\n"


def component_links(rng):
    return (
        "A [link with bracket-like text](https://example.com/a_(b)) and [another][ref-link].\n"
        "Plain brackets [like this] stay text.\n\n"
        "[ref-link]: https://example.org/reference \"Reference title\"\n"
    )


def component_ordered_start(rng):
    return "3. third item\n4. fourth item\n5. fifth item\n"


def component_quote_list(rng):
    return "> A quote\n>\n> - quoted item\n>   continued text\n> - second item\n"


def component_heading(rng, index):
    variant = rng.randrange(4)
    if variant == 0:
        return f"## Heading with closing signs ##\n"
    if variant == 1:
        return f"Setext heading {index}\n----------------\n"
    if variant == 2:
        return f"## Unicode heading こんにちは مرحبا\n"
    return f"## Ordinary heading {index}\n"


def component_nonlatin(rng):
    return "Unicode prose: こんにちは世界, مرحبا بالعالم,  , και καλή χρονιά. Wide characters ＡＢＣ and combining é stay unchanged.\n"


def component_hard_break(rng):
    return "First line ends in a deliberate hard break.  \nThe next line must stay a separate visual line.\n"


def component_reference_definitions(rng):
    return "[alpha]: https://alpha.example.com\n[beta]: <https://beta.example.com/path> \"Optional title\"\n\nUse [alpha] and [beta][] here.\n"


def component_emphasis_mix(rng):
    return "This has *italic text*, _other italic_, **strong text**, and __other strong__ in ordinary prose.\n"


def component_bare_link(rng):
    return "The bare link https://example.com/path?q=1 is ordinary documentation text.\n"


def component_mkdocs(rng):
    return (
        "!!! note \"Generated note\"\n"
        "    Admonition text with `code`.\n"
        "\n"
        "    - admonition item\n"
        "\n"
        "??? question \"Collapsible\"\n"
        "    Hidden text.\n"
        "\n"
        "- An item with a table:\n"
        "\n"
        "    | A | B |\n"
        "    | --- | --- |\n"
        "    | 1 | 2 |\n"
        "\n"
        "- The next item.\n"
    )


def component_mdx(rng):
    return "import {Note} from './note'\n\n<Note tone=\"info\">MDX component text with `code`.</Note>\n\n{/* an MDX comment */}\n"


def component_mathish(rng):
    return "A formula-like line with x = y and ordinary prose, followed by a fenced block.\n\n```math\na + b = c\n```\n"


def component_obsidian(rng):
    return "A note about #project-tag and [[internal links]] with ordinary prose.\n"


def component_kramdown(rng):
    return "A kramdown-style paragraph.\n{:.note}\n\nTerm\n: definition text\n"


def component_colon_fence(rng):
    return ":::python\nprint('colon fence')\n:::\n"


def component_myst(rng):
    return "```{note}\nA MyST directive body.\n```\n\nA {ref}`target` role in prose.\n"


def component_hugo(rng):
    return "A Hugo-style block attribute example.\n{class=\"note\" id=\"generated\"}\n"


def component_gherkin(rng):
    return "## Scenario: generated example\n\nGiven an ordinary precondition\nWhen an action happens\nThen a result is visible\n"


def component_ghaw(rng):
    return "<!--#if github.event_name == 'push' -->\nConditional documentation text.\n<!--#/if-->\n"


BASE_COMPONENTS = [
    component_nested_list_code,
    component_table,
    component_html_block,
    component_footnote,
    component_tasks,
    component_links,
    component_ordered_start,
    component_quote_list,
    component_nonlatin,
    component_hard_break,
    component_reference_definitions,
    component_emphasis_mix,
    component_bare_link,
]

FLAVOR_COMPONENTS = {
    "mkdocs": [component_mkdocs],
    "mdx": [component_mdx],
    "pandoc": [component_mathish],
    "quarto": [component_mathish],
    "obsidian": [component_obsidian],
    "kramdown": [component_kramdown],
    "azure_devops": [component_colon_fence],
    "myst": [component_myst],
    "hugo": [component_hugo],
    "mdg": [component_gherkin],
    "gh-aw": [component_ghaw],
}


def generate_documents(target: Path, count: int, flavor: str):
    target.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)
    made = []
    for index in range(count):
        local = random.Random(rng.randrange(2**32))
        parts = []
        if local.random() < 0.18:
            parts.append(front_matter(local))
        parts.append(f"# Generated document {index}\n")
        pieces = local.sample(BASE_COMPONENTS, 5 + local.randrange(4))
        parts.append(component_heading(local, index))
        parts.extend(piece(local) for piece in pieces)
        flavor_pieces = FLAVOR_COMPONENTS.get(flavor, [])
        if flavor_pieces and local.random() < 0.55:
            parts.extend(piece(local) for piece in flavor_pieces)
        # A fixed lint-clean sentinel makes final-line preservation meaningful:
        # any change to this line is unexpected rather than merely a fix to a
        # randomly selected construct that happened to be last.
        parts.append("Generated preservation sentinel omega 20270101.")
        text = ""
        for part_index, part in enumerate(parts):
            body = part.rstrip("\n")
            if part_index == 0:
                text = body
            else:
                blank_probability = 0.55 if index % 5 == 0 else 0.96
                separator = "\n\n" if local.random() < blank_probability else "\n"
                text += separator + body
        text += "\n"
        # A minority exercise preservation rather than generation: CRLF, BOM, and no final newline.
        newline = "crlf" if local.random() < 0.13 else "lf"
        bom = local.random() < 0.05
        final_newline = local.random() >= 0.10
        if newline == "crlf":
            data_text = text.replace("\n", "\r\n")
        else:
            data_text = text
        if not final_newline:
            data_text = data_text.rstrip("\r\n")
        data = data_text.encode("utf-8")
        if bom:
            data = b"\xef\xbb\xbf" + data
        name = f"gen-{index:05d}.md"
        (target / name).write_bytes(data)
        made.append(name)
    return made


def run_command(command, cwd, timeout=900):
    started = time.time()
    try:
        proc = subprocess.run(
            command,
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
        )
        return {
            "argv": command,
            "returncode": proc.returncode,
            "stdout_tail": proc.stdout[-5000:],
            "stderr_tail": proc.stderr[-5000:],
            "seconds": round(time.time() - started, 3),
            "stdout_file": None,
        }
    except subprocess.TimeoutExpired as exc:
        return {
            "argv": command,
            "returncode": "timeout",
            "stdout_tail": (exc.stdout or "")[-5000:] if isinstance(exc.stdout, str) else "",
            "stderr_tail": (exc.stderr or "")[-5000:] if isinstance(exc.stderr, str) else "",
            "seconds": round(time.time() - started, 3),
            "stdout_file": None,
        }


def flavor_args(flavor: str):
    return [] if flavor == "default" else ["--flavor", flavor]


def run_check_json(rumdl: str, flavor: str, path: Path, cwd: Path, output_file: Path):
    command = [
        rumdl,
        "check",
        "--no-config",
        "--no-cache",
        "--color",
        "never",
        *flavor_args(flavor),
        "--output-format",
        "json",
        str(path),
    ]
    started = time.time()
    proc = subprocess.run(command, cwd=cwd, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=900, check=False)
    output_file.write_text(proc.stdout, encoding="utf-8")
    try:
        warnings = json.loads(proc.stdout) if proc.stdout.strip() else []
        if not isinstance(warnings, list):
            warnings = []
    except json.JSONDecodeError:
        warnings = []
    result = {
        "argv": command,
        "returncode": proc.returncode,
        "stderr_tail": proc.stderr[-5000:],
        "seconds": round(time.time() - started, 3),
        "warning_count": len(warnings),
        "output_file": str(output_file),
    }
    return warnings, result


def rules_by_file(warnings):
    result = {}
    fixable = {}
    for warning in warnings:
        if not isinstance(warning, dict):
            continue
        filename = str(warning.get("file", ""))
        rule = str(warning.get("rule", ""))
        if rule:
            result.setdefault(filename, set()).add(rule)
            if warning.get("fixable"):
                fixable.setdefault(filename, set()).add(rule)
    return result, fixable


def matching_key(filename: str, mapping):
    if filename in mapping:
        return mapping[filename]
    base = Path(filename).name
    for key, value in mapping.items():
        if Path(key).name == base:
            return value
    return set()


def byte_facts(data: bytes):
    return {
        "bom": data.startswith(b"\xef\xbb\xbf"),
        "crlf": data.count(b"\r\n"),
        "lf_total": data.count(b"\n"),
        "ends_newline": data.endswith(b"\n") or data.endswith(b"\r"),
        "trailing_newlines": len(data) - len(data.rstrip(b"\r\n")),
        "bytes": len(data),
    }


def final_logical_line(data: bytes):
    lines = data.splitlines()
    return lines[-1] if lines else b""


def small_diff(before: bytes, after: bytes, max_lines=24):
    before_text = decode_text(before).splitlines(keepends=True)
    after_text = decode_text(after).splitlines(keepends=True)
    diff = list(difflib.unified_diff(before_text, after_text, fromfile="before", tofile="after", n=2))
    if len(diff) > max_lines:
        diff = diff[:max_lines] + ["... diff truncated ...\n"]
    return "".join(diff)


def analyze_tree(original: Path, fixed: Path, second: Path, flavor: str, initial_rules, initial_fixable, final_rules, final_fixable):
    records = []
    totals = {
        "files": 0,
        "changed_bytes": 0,
        "same_bytes": 0,
        "cmark_semantic_differences": 0,
        "python_markdown_semantic_differences": 0,
        "bom_changes": 0,
        "newline_style_changes": 0,
        "final_newline_changes": 0,
        "last_line_changes": 0,
        "not_idempotent": 0,
        "remaining_fixable_files": 0,
        "render_errors": 0,
    }
    for before_path in sorted(original.glob("*.md")):
        after_path = fixed / before_path.name
        second_path = second / before_path.name
        if not after_path.exists():
            records.append({"file": before_path.name, "missing_after": True})
            continue
        totals["files"] += 1
        before = before_path.read_bytes()
        after = after_path.read_bytes()
        again = second_path.read_bytes() if second_path.exists() else b""
        changed = before != after
        totals["changed_bytes" if changed else "same_bytes"] += 1
        before_facts = byte_facts(before)
        after_facts = byte_facts(after)
        byte_changes = {}
        if before_facts["bom"] != after_facts["bom"]:
            byte_changes["bom"] = [before_facts["bom"], after_facts["bom"]]
            totals["bom_changes"] += 1
        before_crlf = before_facts["crlf"] > 0 and before_facts["crlf"] == before_facts["lf_total"]
        after_crlf = after_facts["crlf"] > 0 and after_facts["crlf"] == after_facts["lf_total"]
        if before_crlf != after_crlf:
            byte_changes["line_endings"] = ["crlf" if before_crlf else "lf-or-mixed", "crlf" if after_crlf else "lf-or-mixed"]
            totals["newline_style_changes"] += 1
        if before_facts["ends_newline"] != after_facts["ends_newline"]:
            byte_changes["ends_newline"] = [before_facts["ends_newline"], after_facts["ends_newline"]]
            totals["final_newline_changes"] += 1
        before_last = final_logical_line(before)
        after_last = final_logical_line(after)
        if before_last != after_last:
            byte_changes["last_line"] = "content changed"
            totals["last_line_changes"] += 1
        not_idempotent = after != again
        if not_idempotent:
            totals["not_idempotent"] += 1
        remaining = sorted(matching_key(before_path.name, final_fixable))
        if remaining:
            totals["remaining_fixable_files"] += 1
        record = {
            "file": before_path.name,
            "changed": changed,
            "byte_changes": byte_changes,
            "not_idempotent": not_idempotent,
            "before_sha256": sha256_bytes(before),
            "after_sha256": sha256_bytes(after),
            "second_sha256": sha256_bytes(again),
            "initial_rules": sorted(matching_key(before_path.name, initial_rules)),
            "initial_fixable_rules": sorted(matching_key(before_path.name, initial_fixable)),
            "final_rules": sorted(matching_key(before_path.name, final_rules)),
            "remaining_fixable_rules": remaining,
        }
        if changed:
            before_text = decode_text(before)
            after_text = decode_text(after)
            try:
                before_canon = render_cmark(before_text)
                after_canon = render_cmark(after_text)
                cmark_differs = before_canon != after_canon
            except Exception as exc:
                before_canon = after_canon = ""
                cmark_differs = False
                record["render_error"] = str(exc)
                totals["render_errors"] += 1
            record["cmark_semantic_difference"] = cmark_differs
            if cmark_differs:
                totals["cmark_semantic_differences"] += 1
                record["before_cmark_sha256"] = sha256_bytes(before_canon.encode())
                record["after_cmark_sha256"] = sha256_bytes(after_canon.encode())
            if flavor == "mkdocs" and python_markdown is not None:
                try:
                    before_pymd = render_python_markdown(before_text)
                    after_pymd = render_python_markdown(after_text)
                    pymd_differs = before_pymd != after_pymd
                except Exception as exc:
                    before_pymd = after_pymd = ""
                    pymd_differs = False
                    record["python_markdown_render_error"] = str(exc)
                record["python_markdown_semantic_difference"] = pymd_differs
                if pymd_differs:
                    totals["python_markdown_semantic_differences"] += 1
                    record["before_python_markdown_sha256"] = sha256_bytes(before_pymd.encode())
                    record["after_python_markdown_sha256"] = sha256_bytes(after_pymd.encode())
            if cmark_differs or record.get("python_markdown_semantic_difference") or byte_changes or not_idempotent or remaining:
                record["diff_excerpt"] = small_diff(before, after)
                record["before_excerpt"] = decode_text(before)[:1000]
                record["after_excerpt"] = decode_text(after)[:1000]
        records.append(record)

    for record in records:
        kind = "real" if record["file"].startswith("real-") else "generated"
        totals[f"{kind}_files"] = totals.get(f"{kind}_files", 0) + 1
        if record.get("changed"):
            totals[f"{kind}_changed_bytes"] = totals.get(f"{kind}_changed_bytes", 0) + 1
        if record.get("cmark_semantic_difference"):
            totals[f"{kind}_cmark_semantic_differences"] = totals.get(f"{kind}_cmark_semantic_differences", 0) + 1
        if record.get("python_markdown_semantic_difference"):
            totals[f"{kind}_python_markdown_semantic_differences"] = totals.get(f"{kind}_python_markdown_semantic_differences", 0) + 1
        if record.get("byte_changes"):
            totals[f"{kind}_preservation_changes"] = totals.get(f"{kind}_preservation_changes", 0) + 1
        if record.get("byte_changes", {}).get("last_line"):
            totals[f"{kind}_last_line_changes"] = totals.get(f"{kind}_last_line_changes", 0) + 1
        if record.get("not_idempotent"):
            totals[f"{kind}_not_idempotent"] = totals.get(f"{kind}_not_idempotent", 0) + 1
    for kind in ("real", "generated"):
        for suffix in (
            "files",
            "changed_bytes",
            "cmark_semantic_differences",
            "python_markdown_semantic_differences",
            "preservation_changes",
            "last_line_changes",
            "not_idempotent",
        ):
            totals.setdefault(f"{kind}_{suffix}", 0)
    return totals, records


def write_markdown_summary(out: Path, flavor: str, totals, semantic_records, byte_records, nonidem_records, remaining_records, real_statuses, run_infos, check_fix_differences):
    lines = [
        f"# rumdl semantic walk: {flavor}",
        "",
        "| measure | count |",
        "| --- | ---: |",
        f"| files compared | {totals['files']} |",
        f"| files whose bytes changed | {totals['changed_bytes']} |",
        f"| files byte-identical | {totals['same_bytes']} |",
        f"| cmark-gfm canonical HTML differences | {totals['cmark_semantic_differences']} |",
        f"| Python-Markdown canonical HTML differences | {totals['python_markdown_semantic_differences']} |",
        f"| BOM changes | {totals['bom_changes']} |",
        f"| line-ending style changes | {totals['newline_style_changes']} |",
        f"| final-newline presence changes | {totals['final_newline_changes']} |",
        f"| final logical line content changes | {totals['last_line_changes']} |",
        f"| files changed by the second run | {totals['not_idempotent']} |",
        f"| files with fixable findings left | {totals['remaining_fixable_files']} |",
        f"| real files compared | {totals['real_files']} |",
        f"| real files whose bytes changed | {totals['real_changed_bytes']} |",
        f"| real cmark-gfm canonical HTML differences | {totals['real_cmark_semantic_differences']} |",
        f"| real Python-Markdown canonical HTML differences | {totals['real_python_markdown_semantic_differences']} |",
        f"| real byte or preservation changes | {totals['real_preservation_changes']} |",
        f"| generated files compared | {totals['generated_files']} |",
        f"| generated files whose bytes changed | {totals['generated_changed_bytes']} |",
        f"| generated cmark-gfm canonical HTML differences | {totals['generated_cmark_semantic_differences']} |",
        f"| generated Python-Markdown canonical HTML differences | {totals['generated_python_markdown_semantic_differences']} |",
        f"| generated byte or preservation changes | {totals['generated_preservation_changes']} |",
        "",
        "## Runs",
        "",
    ]
    for info in run_infos:
        lines.append(f"- `{' '.join(map(str, info['argv']))}` exited `{info['returncode']}` in {info['seconds']}s")
    lines.extend(["", "## Real file downloads", ""])
    ok = sum(1 for item in real_statuses if item.get("ok"))
    lines.append(f"Downloaded and used {ok} real files from {len(REAL_SOURCES)} candidates.")
    lines.append("")
    lines.extend(["## fmt versus check --fix", ""])
    if check_fix_differences:
        lines.append(f"`check --fix` differed from `fmt` in {len(check_fix_differences)} files: " + ", ".join(f"`{name}`" for name in check_fix_differences[:20]))
    else:
        lines.append("`check --fix` produced byte-identical output to `fmt` for every compared file.")
    lines.append("")
    for title, rows in [
        ("cmark-gfm semantic differences", semantic_records),
        ("byte or preservation differences", byte_records),
        ("second-run differences", nonidem_records),
        ("fixable findings left", remaining_records),
    ]:
        lines.extend([f"## {title}", ""])
        if not rows:
            lines.append("None.")
        for row in rows[:80]:
            rules = ",".join(row.get("initial_rules", [])) or "none"
            lines.append(f"- `{row['file']}` rules before: {rules}")
        lines.append("")
    (out / f"summary-{flavor}.md").write_text("\n".join(lines), encoding="utf-8")


def bounded_detail_records(rows, limit=500):
    real = [row for row in rows if row["file"].startswith("real-")]
    generated = [row for row in rows if not row["file"].startswith("real-")]
    return (real + generated)[:limit]


def copy_tree_files(source: Path, target: Path):
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for item in source.glob("*.md"):
        shutil.copy2(item, target / item.name)


def tree_differences(left: Path, right: Path):
    names = sorted({item.name for item in left.glob("*.md")} | {item.name for item in right.glob("*.md")})
    different = []
    for name in names:
        left_file = left / name
        right_file = right / name
        if not left_file.exists() or not right_file.exists() or left_file.read_bytes() != right_file.read_bytes():
            different.append(name)
    return different


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--flavor", required=True, choices=sorted(FLAVORS))
    parser.add_argument("--cases", type=int, default=5000)
    parser.add_argument("--real-limit", type=int, default=60)
    parser.add_argument("--out", required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--rumdl", default="rumdl")
    args = parser.parse_args()

    out = Path(args.out).resolve()
    work = Path(args.work).resolve()
    out.mkdir(parents=True, exist_ok=True)
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)

    original = work / "original"
    fixed = work / "fixed"
    check_fixed = work / "check-fixed"
    first = work / "first"
    second = work / "second"
    original.mkdir()
    real_statuses = download_real_files(original, args.real_limit)
    generated = generate_documents(original, args.cases, args.flavor)
    copy_tree_files(original, fixed)
    copy_tree_files(original, check_fixed)

    run_infos = []
    initial_warnings, initial_info = run_check_json(args.rumdl, args.flavor, original, work, out / f"initial-check-{args.flavor}.json")
    run_infos.append(initial_info)

    fmt_command = [args.rumdl, "fmt", "--no-config", "--no-cache", "--color", "never", *flavor_args(args.flavor), str(fixed)]
    first_fmt = run_command(fmt_command, work)
    run_infos.append(first_fmt)

    check_fix_command = [
        args.rumdl,
        "check",
        "--fix",
        "--no-config",
        "--no-cache",
        "--color",
        "never",
        *flavor_args(args.flavor),
        str(check_fixed),
    ]
    check_fix = run_command(check_fix_command, work)
    run_infos.append(check_fix)
    check_fix_differences = tree_differences(fixed, check_fixed)

    copy_tree_files(fixed, first)
    second_fmt = run_command(fmt_command, work)
    run_infos.append(second_fmt)
    copy_tree_files(fixed, second)

    final_warnings, final_info = run_check_json(args.rumdl, args.flavor, fixed, work, out / f"final-check-{args.flavor}.json")
    run_infos.append(final_info)

    initial_rules, initial_fixable = rules_by_file(initial_warnings)
    final_rules, final_fixable = rules_by_file(final_warnings)
    totals, records = analyze_tree(original, first, second, args.flavor, initial_rules, initial_fixable, final_rules, final_fixable)

    semantic_records = [r for r in records if r.get("cmark_semantic_difference") or r.get("python_markdown_semantic_difference")]
    byte_records = [r for r in records if r.get("byte_changes")]
    nonidem_records = [r for r in records if r.get("not_idempotent")]
    remaining_records = [r for r in records if r.get("remaining_fixable_rules")]

    # Keep detailed artifacts bounded while preserving enough evidence for triage.
    detailed = {
        "flavor": args.flavor,
        "seed": SEED,
        "cases_requested": args.cases,
        "generated_cases": len(generated),
        "real_downloaded": sum(1 for item in real_statuses if item.get("ok")),
        "totals": totals,
        "check_fix_differences_from_fmt": check_fix_differences,
        "real_statuses": real_statuses,
        "run_infos": run_infos,
        "semantic_records": bounded_detail_records(semantic_records),
        "byte_records": bounded_detail_records(byte_records),
        "nonidem_records": bounded_detail_records(nonidem_records),
        "remaining_records": bounded_detail_records(remaining_records),
        "all_changed_index": [
            {
                "file": r["file"],
                "changed": r.get("changed"),
                "cmark": bool(r.get("cmark_semantic_difference")),
                "python_markdown": bool(r.get("python_markdown_semantic_difference")),
                "byte_changes": bool(r.get("byte_changes")),
                "not_idempotent": bool(r.get("not_idempotent")),
                "initial_rules": r.get("initial_rules", []),
                "remaining_fixable_rules": r.get("remaining_fixable_rules", []),
            }
            for r in records
            if r.get("changed")
        ],
    }
    (out / f"result-{args.flavor}.json").write_text(json.dumps(detailed, indent=2, ensure_ascii=False), encoding="utf-8")
    write_markdown_summary(out, args.flavor, totals, semantic_records, byte_records, nonidem_records, remaining_records, real_statuses, run_infos, check_fix_differences)

    print(json.dumps({"flavor": args.flavor, "totals": totals, "semantic_files": [r["file"] for r in semantic_records[:30]]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
