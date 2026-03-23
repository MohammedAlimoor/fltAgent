"""Web research tools for the ADK agent (2 tools).

These tools let the agent fetch package documentation from pub.dev
and retrieve content from web pages for research purposes.
"""

import logging
import re
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

_ALLOWED_HOSTS = {
    "pub.dev",
    "api.pub.dev",
    "raw.githubusercontent.com",
    "dart.dev",
    "api.flutter.dev",
    "docs.flutter.dev",
    "flutter.dev",
}

_TIMEOUT = 15  # seconds


def _extract_readme_from_html(html: str) -> str:
    """Extract README content from pub.dev package page HTML."""
    # pub.dev renders README inside <div class="detail-tab-content">
    # or inside the markdown-body section
    readme = ""

    # Try to find the markdown content section
    patterns = [
        r'<div[^>]*class="[^"]*detail-tab-content[^"]*"[^>]*>(.*?)</div>\s*</div>\s*</div>',
        r'<div[^>]*class="[^"]*markdown-body[^"]*"[^>]*>(.*?)</div>',
    ]
    for pattern in patterns:
        match = re.search(pattern, html, re.DOTALL)
        if match:
            readme = match.group(1)
            break

    if not readme:
        # Fallback: grab everything between the readme tab markers
        match = re.search(
            r'-tab-content"[^>]*>(.*?)<footer',
            html,
            re.DOTALL,
        )
        if match:
            readme = match.group(1)

    if readme:
        # Strip HTML tags but preserve code blocks
        readme = re.sub(r"<pre[^>]*>(.*?)</pre>", r"\n```\n\1\n```\n", readme, flags=re.DOTALL)
        readme = re.sub(r"<code[^>]*>(.*?)</code>", r"`\1`", readme, flags=re.DOTALL)
        readme = re.sub(r"<h[1-6][^>]*>(.*?)</h[1-6]>", r"\n## \1\n", readme, flags=re.DOTALL)
        readme = re.sub(r"<li[^>]*>(.*?)</li>", r"- \1", readme, flags=re.DOTALL)
        readme = re.sub(r"<br\s*/?>", "\n", readme)
        readme = re.sub(r"<[^>]+>", "", readme)
        readme = re.sub(r"&lt;", "<", readme)
        readme = re.sub(r"&gt;", ">", readme)
        readme = re.sub(r"&amp;", "&", readme)
        readme = re.sub(r"&quot;", '"', readme)
        readme = re.sub(r"&#39;", "'", readme)
        readme = re.sub(r"\n{3,}", "\n\n", readme)
        readme = readme.strip()

    return readme


def _fetch_github_readme(client: httpx.Client, repository: str, package: str) -> str:
    """Try to fetch README.md from GitHub repository."""
    if not repository or "github.com" not in repository:
        return ""

    try:
        repo_path = repository.rstrip("/").replace("https://github.com/", "")
        parts = repo_path.split("/")
        if len(parts) < 2:
            return ""

        owner, repo = parts[0], parts[1]

        # Extract sub_path: strip "tree/<branch>/" if present
        # e.g. "fluttercommunity/plus_plugins/tree/main/packages/foo/foo"
        sub_path = ""
        remaining = parts[2:]
        if remaining and remaining[0] == "tree" and len(remaining) >= 2:
            # Skip "tree/<branch>", keep the rest
            sub_path = "/".join(remaining[2:])
        elif remaining:
            sub_path = "/".join(remaining)

        paths_to_try = []
        if sub_path:
            # Exact path from repository URL
            for branch in ("main", "master"):
                paths_to_try.append(
                    f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{sub_path}/README.md"
                )
        # Common monorepo patterns
        for branch in ("main", "master"):
            paths_to_try.extend([
                f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/packages/{package}/{package}/README.md",
                f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/packages/{package}/README.md",
                f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/README.md",
            ])

        for url in paths_to_try:
            try:
                r = client.get(url)
                if r.status_code == 200 and len(r.text) > 50:
                    return r.text
            except Exception:
                continue
    except Exception:
        pass

    return ""


def pub_info(package: str) -> dict:
    """Fetch package info, README, and usage examples from pub.dev. Use this BEFORE writing code that depends on a package to learn the correct API, import paths, and class names.

    Args:
        package: The package name on pub.dev, e.g. 'package_info_plus', 'provider'.

    Returns:
        dict with package version, description, dependencies, and README content showing correct usage.
    """
    try:
        with httpx.Client(timeout=_TIMEOUT, follow_redirects=True) as client:
            # 1. Get package metadata from API
            meta_resp = client.get(f"https://pub.dev/api/packages/{package}")
            if meta_resp.status_code == 404:
                return {"status": "error", "error_message": f"Package '{package}' not found on pub.dev"}
            meta_resp.raise_for_status()
            meta = meta_resp.json()

            latest = meta.get("latest", {})
            pubspec = latest.get("pubspec", {})
            version = latest.get("version", "unknown")
            description = pubspec.get("description", "")
            deps = pubspec.get("dependencies", {})
            repository = pubspec.get("repository", pubspec.get("homepage", ""))

            # 2. Fetch README — try pub.dev HTML page first, then GitHub raw
            readme_content = ""

            # Strategy A: Scrape README from pub.dev package page
            try:
                page_resp = client.get(f"https://pub.dev/packages/{package}")
                if page_resp.status_code == 200:
                    readme_content = _extract_readme_from_html(page_resp.text)
            except Exception:
                pass

            # Strategy B: Fetch from GitHub raw
            if not readme_content:
                readme_content = _fetch_github_readme(client, repository, package)

            # Truncate README if too long (keep first 4000 chars for context window)
            if len(readme_content) > 4000:
                readme_content = readme_content[:4000] + "\n\n... (truncated)"

            result_parts = [
                f"# {package} v{version}",
                f"\n{description}",
                f"\nRepository: {repository}" if repository else "",
                f"\nDependencies: {', '.join(deps.keys())}" if deps else "",
            ]

            if readme_content:
                result_parts.append(f"\n## README\n\n{readme_content}")
            else:
                result_parts.append("\n(README not available — use web_fetch on the repository URL for docs)")

            return {"status": "success", "result": "\n".join(result_parts)}

    except httpx.HTTPStatusError as e:
        return {"status": "error", "error_message": f"pub.dev API error: {e.response.status_code}"}
    except Exception as e:
        logger.exception(f"pub_info error for {package}")
        return {"status": "error", "error_message": f"Failed to fetch package info: {e}"}


def web_fetch(url: str) -> dict:
    """Fetch content from a web URL for research. Only allowed for documentation sites (pub.dev, flutter.dev, dart.dev, GitHub raw files).

    Args:
        url: The URL to fetch content from. Must be a documentation site.

    Returns:
        dict with the page content (HTML stripped to text).
    """
    try:
        parsed = urlparse(url)
        if parsed.hostname not in _ALLOWED_HOSTS:
            return {
                "status": "error",
                "error_message": f"Domain '{parsed.hostname}' not allowed. Allowed: {', '.join(sorted(_ALLOWED_HOSTS))}",
            }

        with httpx.Client(timeout=_TIMEOUT, follow_redirects=True) as client:
            resp = client.get(url, headers={"User-Agent": "fAgent/1.0"})
            resp.raise_for_status()

            content = resp.text
            content_type = resp.headers.get("content-type", "")

            # Strip HTML tags for cleaner output
            if "text/html" in content_type:
                content = re.sub(r"<script[^>]*>.*?</script>", "", content, flags=re.DOTALL)
                content = re.sub(r"<style[^>]*>.*?</style>", "", content, flags=re.DOTALL)
                content = re.sub(r"<[^>]+>", " ", content)
                content = re.sub(r"\s+", " ", content).strip()

            # Truncate to keep context window manageable
            if len(content) > 6000:
                content = content[:6000] + "\n\n... (truncated)"

            return {"status": "success", "result": content}

    except httpx.HTTPStatusError as e:
        return {"status": "error", "error_message": f"HTTP {e.response.status_code}: {url}"}
    except Exception as e:
        logger.exception(f"web_fetch error for {url}")
        return {"status": "error", "error_message": f"Failed to fetch URL: {e}"}
