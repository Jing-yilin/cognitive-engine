"""arXiv collector"""
import xml.etree.ElementTree as ET
import re
from datetime import datetime, timedelta
from .base import BaseCollector

ARXIV_API = "http://export.arxiv.org/api/query"


class ArxivCollector(BaseCollector):
    name = "arxiv"
    
    async def collect(self) -> list[dict]:
        categories = self.config.get("categories", ["cs.AI", "cs.LG"])
        max_results = self.config.get("max_results", 50)
        sort_by = self.config.get("sort_by", "submittedDate")
        
        # arXiv has ~1 day delay, so default to yesterday if no date specified
        date_offset = self.config.get("date_offset", -1)
        if not self.date_from and not self.date_to and date_offset:
            target_date = datetime.now() + timedelta(days=date_offset)
            self.date_from = target_date.strftime("%Y-%m-%d")
            self.date_to = target_date.strftime("%Y-%m-%d")
        
        results = []
        seen = set()
        
        for category in categories:
            papers = await self._search_category(category, max_results, sort_by)
            for paper in papers:
                paper_id = paper.get("id", "")
                if paper_id and paper_id not in seen:
                    seen.add(paper_id)
                    results.append(paper)
        
        return [self.normalize(r) for r in results]
    
    async def _search_category(self, category: str, max_results: int, sort_by: str) -> list[dict]:
        """Search papers in a category"""
        try:
            # Build query with optional date range
            query = f"cat:{category}"
            
            url = f"{ARXIV_API}?search_query=cat:{category}&sortBy={sort_by}&sortOrder=descending&max_results={max_results}"
            xml_data = await self.http.get(url)
            papers = self._parse_response(xml_data, category)
            
            # Additional date filtering since arXiv date search can be imprecise
            papers = self.filter_by_date_range(papers)
            
            return papers
        except Exception as e:
            print(f"[arxiv] Error searching {category}: {e}")
            return []
    
    def _parse_response(self, xml_data: str, category: str) -> list[dict]:
        """Parse arXiv API response"""
        papers = []
        ns = {
            "atom": "http://www.w3.org/2005/Atom",
            "arxiv": "http://arxiv.org/schemas/atom"
        }
        
        try:
            root = ET.fromstring(xml_data)
            
            for entry in root.findall("atom:entry", ns):
                paper_id = entry.find("atom:id", ns)
                title = entry.find("atom:title", ns)
                summary = entry.find("atom:summary", ns)
                published = entry.find("atom:published", ns)
                
                # Get authors
                authors = []
                for author in entry.findall("atom:author", ns):
                    name = author.find("atom:name", ns)
                    if name is not None and name.text:
                        authors.append(name.text)
                
                # Get categories
                categories = []
                for cat in entry.findall("arxiv:primary_category", ns):
                    term = cat.get("term")
                    if term:
                        categories.append(term)
                for cat in entry.findall("atom:category", ns):
                    term = cat.get("term")
                    if term and term not in categories:
                        categories.append(term)
                
                # Get PDF link
                pdf_link = ""
                for link in entry.findall("atom:link", ns):
                    if link.get("title") == "pdf":
                        pdf_link = link.get("href", "")
                        break
                
                if paper_id is not None:
                    arxiv_id = paper_id.text.split("/abs/")[-1] if paper_id.text else ""
                    
                    papers.append({
                        "id": arxiv_id,
                        "type": "paper",
                        "title": self._clean_text(title.text if title is not None else ""),
                        "content": self._clean_text(summary.text if summary is not None else ""),
                        "url": paper_id.text if paper_id.text else "",
                        "author": ", ".join(authors[:3]) + ("..." if len(authors) > 3 else ""),
                        "author_url": "",
                        "score": 0,
                        "score_type": "",
                        "tags": categories[:5],
                        "created_at": published.text if published is not None else "",
                        "raw": {
                            "category": category,
                            "all_authors": authors,
                            "pdf_link": pdf_link
                        },
                    })
        except ET.ParseError as e:
            print(f"[arxiv] Parse error: {e}")
        
        return papers
    
    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        # Remove extra whitespace
        return re.sub(r'\s+', ' ', text).strip()
