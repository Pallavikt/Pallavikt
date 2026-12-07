
import subprocess
import sys
import html
from pathlib import Path
from collections import defaultdict

LANGUAGES = {
    ".java": ("Java", "#b07219"),
    ".py": ("Python", "#3572A5"),
    ".html": ("HTML", "#e34c26"),
    ".htm": ("HTML", "#e34c26"),
    ".css": ("CSS", "#563d7c"),
    ".js": ("JavaScript", "#f1e05a"),
    ".jsx": ("JavaScript", "#f1e05a"),
    ".ts": ("TypeScript", "#3178c6"),
    ".tsx": ("TypeScript", "#3178c6"),
    ".sql": ("SQL", "#e38c00"),
    ".c": ("C", "#555555"),
    ".cpp": ("C++", "#f34b7d"),
    ".h": ("C", "#555555"),
    ".cs": ("C#", "#178600"),
    ".go": ("Go", "#00ADD8"),
    ".php": ("PHP", "#4F5D95"),
    ".rb": ("Ruby", "#701516"),
    ".sh": ("Shell", "#89e051"),
    ".rs": ("Rust", "#dea584"),
    ".xml": ("XML", "#0060ac"),
    ".json": ("JSON", "#292929"),
    ".yml": ("YAML", "#cb171e"),
    ".yaml": ("YAML", "#cb171e"),
}

def run_git(repo, *args, input_data=None):
    return subprocess.check_output(
        ["git", "--git-dir", str(repo), *args],
        input=input_data
    )

def collect_languages(repositories):
    unique_blobs = set()
    blob_sizes = {}
    extension_by_blob = {}

    for repo in repositories:
        print(f"Scanning: {repo}")

        branches = run_git(
            repo, "for-each-ref",
            "--format=%(refname)", "refs/heads/"
        ).decode().splitlines()

        print(f"Branches found: {len(branches)}")

        for branch in branches:
            tree = run_git(repo, "ls-tree", "-r", "-z", branch)

            for entry in tree.split(b"\0"):
                if not entry:
                    continue

                metadata, path = entry.split(b"\t", 1)
                parts = metadata.split()

                if len(parts) != 3 or parts[1] != b"blob":
                    continue

                sha = parts[2].decode()
                filename = path.decode(errors="replace")
                extension = Path(filename).suffix.lower()

                if extension not in LANGUAGES:
                    continue

                unique_blobs.add(sha)
                extension_by_blob[(sha, extension)] = True

        if not branches:
            print(f"Warning: no branches found in {repo}")

    if not unique_blobs:
        raise RuntimeError("No supported source files found.")

    # Obtain object sizes efficiently in one Git command per repository.
    for repo in repositories:
        pending = sorted(
            sha for sha in unique_blobs
            if sha not in blob_sizes
        )

        if not pending:
            break

        result = run_git(
            repo,
            "cat-file",
            "--batch-check=%(objectname) %(objecttype) %(objectsize)",
            input_data=("\n".join(pending) + "\n").encode()
        )

        for line in result.decode().splitlines():
            parts = line.split()
            if len(parts) == 3 and parts[1] == "blob":
                blob_sizes[parts[0]] = int(parts[2])

    totals = defaultdict(int)

    for sha, extension in extension_by_blob:
        if sha in blob_sizes:
            language = LANGUAGES[extension][0]
            totals[language] += blob_sizes[sha]

    return sorted(
        totals.items(),
        key=lambda item: item[1],
        reverse=True
    )


def create_svg(languages, output):
    total = sum(size for _, size in languages)

    if total == 0:
        raise RuntimeError("No source code bytes found.")

    colors = {
        name: next(
            color for label, color in LANGUAGES.values()
            if label == name
        )
        for name, _ in languages
    }

    width = 850
    height = 290
    bar_x = 35
    bar_y = 105
    bar_width = 780
    bar_height = 22

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" rx="12" fill="#0d1117"/>',
        '<rect x="1" y="1" width="848" height="288" '
        'rx="12" fill="none" stroke="#30363d"/>',
        '<text x="35" y="45" fill="#f0f6fc" '
        'font-size="23" font-weight="bold" '
        'font-family="Arial">Most Used Languages</text>',
        '<text x="35" y="72" fill="#8b949e" '
        'font-size="13" font-family="Arial">'
        'All branches • core-java, servlet and jdbc'
        '</text>',
        f'<rect x="{bar_x}" y="{bar_y}" '
        f'width="{bar_width}" height="{bar_height}" '
        'rx="8" fill="#30363d"/>'
    ]

    x = bar_x

    for name, size in languages:
        segment = bar_width * size / total

        if segment < 0.5:
            continue

        svg.append(
            f'<rect x="{x:.2f}" y="{bar_y}" '
            f'width="{segment:.2f}" height="{bar_height}" '
            f'fill="{colors[name]}"/>'
        )
        x += segment

    svg.append(
        f'<text x="{bar_x}" y="158" fill="#c9d1d9" '
        'font-size="13" font-family="Arial">'
        'Language distribution'
        '</text>'
    )

    for i, (name, size) in enumerate(languages[:8]):
        column = i % 2
        row = i // 2

        lx = 40 + column * 390
        ly = 190 + row * 25
        percent = size / total * 100

        svg.append(
            f'<circle cx="{lx}" cy="{ly - 4}" r="5" '
            f'fill="{colors[name]}"/>'
        )

        svg.append(
            f'<text x="{lx + 14}" y="{ly}" '
            f'fill="#c9d1d9" font-size="14" '
            f'font-family="Arial">'
            f'{html.escape(name)} {percent:.2f}%'
            f'</text>'
        )

    svg.append('</svg>')

    Path(output).write_text(
        "\n".join(svg),
        encoding="utf-8"
    )

    print(f"Generated {output}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(
            "Usage: python generate_languages.py "
            "repo1.git repo2.git repo3.git --output languages.svg"
        )

    arguments = sys.argv[1:]
    output = "languages.svg"

    if "--output" in arguments:
        index = arguments.index("--output")
        output = arguments[index + 1]
        del arguments[index:index + 2]

    repositories = [Path(arg) for arg in arguments]

    languages = collect_languages(repositories)

    print("\nLanguage percentages:")

    for name, size in languages:
        print(f"{name}: {size}")

    create_svg(languages, output)
