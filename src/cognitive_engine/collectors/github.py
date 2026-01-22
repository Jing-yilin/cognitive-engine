"""GitHub Trending collector"""
import asyncio
import re
from .base import BaseCollector

GITHUB_TRENDING = "https://github.com/trending"
GITHUB_RAW_URL = "https://raw.githubusercontent.com"


class GitHubCollector(BaseCollector):
    name = "github"
    
    async def collect(self) -> list[dict]:
        languages = self.config.get("languages", ["", "python"])
        since_options = self.config.get("since", ["daily"])
        
        # Collect trending repos
        repos = []
        seen = set()
        
        for lang in languages:
            for since in since_options:
                trending = await self._get_trending(lang, since)
                for repo in trending:
                    repo_id = repo.get("id", "")
                    if repo_id and repo_id not in seen:
                        seen.add(repo_id)
                        repos.append(repo)
        
        # Apply date range filter
        repos = self.filter_by_date_range(repos)
        
        # Concurrently fetch READMEs
        readme_tasks = [self._get_readme(repo["title"]) for repo in repos]
        readmes = await asyncio.gather(*readme_tasks, return_exceptions=True)
        
        for repo, readme in zip(repos, readmes):
            if isinstance(readme, str) and readme:
                repo["readme"] = readme
                repo["has_readme"] = True
            else:
                repo["has_readme"] = False
        
        return [self.normalize(r) for r in repos]
    
    def normalize(self, item: dict) -> dict:
        base = super().normalize(item)
        if item.get("readme"):
            base["content"] = item["readme"]
            base["has_readme"] = True
        else:
            base["has_readme"] = item.get("has_readme", False)
        return base
    
    async def _get_trending(self, language: str = "", since: str = "daily") -> list[dict]:
        """Get trending repos"""
        try:
            url = GITHUB_TRENDING
            if language:
                url = f"{GITHUB_TRENDING}/{language}"
            if since:
                url += f"?since={since}"
            
            html = await self.http.get(url, headers={
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "en-US,en;q=0.9",
            })
            
            repos = []
            repo_pattern = r'<article[^>]*class="[^"]*Box-row[^"]*"[^>]*>.*?</article>'
            articles = re.findall(repo_pattern, html, re.DOTALL)
            
            for article in articles:
                name_match = re.search(r'href="(/[^/]+/[^/"]+)"', article)
                if name_match:
                    repo_path = name_match.group(1).strip("/")
                    
                    desc_match = re.search(r'<p[^>]*class="[^"]*col-9[^"]*"[^>]*>([^<]+)</p>', article)
                    description = desc_match.group(1).strip() if desc_match else ""
                    
                    stars_match = re.search(r'stargazers[^>]*>[\s\S]*?([0-9,]+)\s*</a>', article)
                    stars = int(stars_match.group(1).replace(",", "")) if stars_match else 0
                    
                    repos.append({
                        "id": repo_path.replace("/", "_"),
                        "type": "repo",
                        "title": repo_path,
                        "content": description,
                        "url": f"https://github.com/{repo_path}",
                        "author": repo_path.split("/")[0] if "/" in repo_path else "",
                        "author_url": f"https://github.com/{repo_path.split('/')[0]}" if "/" in repo_path else "",
                        "score": stars,
                        "score_type": "stars",
                        "tags": [language or "all", since],
                        "raw": {"language": language, "since": since},
                    })
            
            return repos
        except Exception as e:
            print(f"[github] Error getting trending ({language}, {since}): {e}")
            return []
    
    async def _get_readme(self, repo_path: str) -> str | None:
        """Fetch README.md from GitHub"""
        if not repo_path or "/" not in repo_path:
            return None
        
        token = self.settings.get("github_token", "")
        headers = {}
        if token:
            headers["Authorization"] = f"token {token}"
        
        for branch in ["main", "master"]:
            for filename in ["README.md", "readme.md", "Readme.md"]:
                try:
                    url = f"{GITHUB_RAW_URL}/{repo_path}/{branch}/{filename}"
                    content = await self.http.get(url, headers=headers)
                    return content[:50000]  # Limit to 50KB
                except:
                    continue
        
        return None
