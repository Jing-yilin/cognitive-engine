"""RSS/Newsletter collector"""
import hashlib
import xml.etree.ElementTree as ET
from html import unescape
import re
from .base import BaseCollector


def _stable_hash(s: str) -> int:
    """Deterministic hash that doesn't change across Python runs."""
    return int(hashlib.md5(s.encode()).hexdigest()[:8], 16)


class RSSCollector(BaseCollector):
    name = "rss"
    
    async def collect(self) -> list[dict]:
        results = []
        
        for feed in self.config.get("feeds", []):
            url = feed.get("url", "")
            name = feed.get("name", "")
            if not url:
                continue
            
            items = await self._fetch_feed(url, name)
            results.extend(items)
        
        # Apply date range filter
        results = self.filter_by_date_range(results)
        
        return [self.normalize(r) for r in results]
    
    async def _fetch_feed(self, url: str, feed_name: str) -> list[dict]:
        """Fetch and parse RSS feed"""
        try:
            xml_data = await self.http.get(url)
            return self._parse_feed(xml_data, feed_name)
        except Exception as e:
            print(f"[rss] Error fetching {feed_name} ({url}): {e}")
            return []
    
    def _parse_feed(self, xml_data: str, feed_name: str) -> list[dict]:
        """Parse RSS/Atom/RDF feed"""
        items = []
        
        try:
            root = ET.fromstring(xml_data)
            
            # Check for RDF format (Nature uses this)
            if "RDF" in root.tag or root.tag.endswith("}RDF"):
                items = self._parse_rdf(root, feed_name)
            elif root.tag == "rss" or root.find("channel") is not None:
                items = self._parse_rss(root, feed_name)
            elif "atom" in root.tag.lower() or root.find("{http://www.w3.org/2005/Atom}entry") is not None:
                items = self._parse_atom(root, feed_name)
            else:
                items = self._parse_generic(root, feed_name)
                
        except ET.ParseError as e:
            print(f"[rss] Parse error for {feed_name}: {e}")
        
        return items[:20]
    
    def _parse_rdf(self, root: ET.Element, feed_name: str) -> list[dict]:
        """Parse RDF/RSS 1.0 format (used by Nature)"""
        items = []
        ns = {
            "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
            "rss": "http://purl.org/rss/1.0/",
            "dc": "http://purl.org/dc/elements/1.1/",
            "prism": "http://prismstandard.org/namespaces/basic/2.0/",
        }
        
        # Find items in RDF format
        for item in root.findall("rss:item", ns):
            title = item.find("rss:title", ns)
            link = item.find("rss:link", ns)
            description = item.find("rss:description", ns)
            dc_date = item.find("dc:date", ns)
            dc_creator = item.find("dc:creator", ns)
            
            link_url = link.text if link is not None else ""
            
            items.append({
                "id": f"{feed_name}_{_stable_hash(link_url or (title.text if title is not None else ''))}",
                "type": "article",
                "title": self._clean_text(title.text if title is not None else ""),
                "content": self._clean_html(description.text if description is not None else ""),
                "url": link_url,
                "author": self._clean_text(dc_creator.text if dc_creator is not None else feed_name),
                "author_url": "",
                "score": 0,
                "score_type": "",
                "tags": [feed_name],
                "created_at": dc_date.text if dc_date is not None else "",
                "raw": {"feed": feed_name},
            })
        
        return items
    
    def _parse_rss(self, root: ET.Element, feed_name: str) -> list[dict]:
        """Parse RSS 2.0 format with content:encoded support"""
        items = []
        channel = root.find("channel")
        if channel is None:
            return items
        
        ns = {"content": "http://purl.org/rss/1.0/modules/content/"}
        
        for item in channel.findall("item"):
            title = item.find("title")
            link = item.find("link")
            description = item.find("description")
            pub_date = item.find("pubDate")
            author = item.find("author")
            
            # Try content:encoded first
            content_encoded = item.find("content:encoded", ns)
            if content_encoded is None:
                for child in item:
                    if "encoded" in child.tag.lower():
                        content_encoded = child
                        break
            
            full_content = ""
            if content_encoded is not None and content_encoded.text:
                full_content = self._clean_html(content_encoded.text)
            elif description is not None and description.text:
                full_content = self._clean_html(description.text)
            
            link_url = link.text if link is not None else ""
            
            items.append({
                "id": f"{feed_name}_{_stable_hash(link_url or (title.text if title is not None else ''))}",
                "type": "article",
                "title": self._clean_text(title.text if title is not None else ""),
                "content": full_content,
                "url": link_url,
                "author": self._clean_text(author.text if author is not None else feed_name),
                "author_url": "",
                "score": 0,
                "score_type": "",
                "tags": [feed_name],
                "created_at": pub_date.text if pub_date is not None else "",
                "has_full_content": len(full_content) > 500,
                "raw": {"feed": feed_name},
            })
        
        return items
    
    def _parse_atom(self, root: ET.Element, feed_name: str) -> list[dict]:
        """Parse Atom format"""
        items = []
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        
        entries = root.findall("atom:entry", ns) or root.findall("entry")
        
        for entry in entries:
            title = entry.find("atom:title", ns)
            if title is None:
                title = entry.find("title")
            link = entry.find("atom:link", ns)
            if link is None:
                link = entry.find("link")
            content_elem = entry.find("atom:content", ns)
            if content_elem is None:
                content_elem = entry.find("content")
            summary = entry.find("atom:summary", ns)
            if summary is None:
                summary = entry.find("summary")
            published = entry.find("atom:published", ns)
            if published is None:
                published = entry.find("published")
            if published is None:
                published = entry.find("atom:updated", ns)
            if published is None:
                published = entry.find("updated")
            author_elem = entry.find("atom:author", ns)
            if author_elem is None:
                author_elem = entry.find("author")
            
            link_url = ""
            if link is not None:
                link_url = link.get("href", "") or link.text or ""
            
            author_name = feed_name
            if author_elem is not None:
                name_elem = author_elem.find("atom:name", ns)
                if name_elem is None:
                    name_elem = author_elem.find("name")
                if name_elem is not None:
                    author_name = name_elem.text or feed_name
            
            full_content = ""
            if content_elem is not None and content_elem.text:
                full_content = self._clean_html(content_elem.text)
            elif summary is not None and summary.text:
                full_content = self._clean_html(summary.text)
            
            items.append({
                "id": f"{feed_name}_{_stable_hash(link_url or (title.text if title is not None else ''))}",
                "type": "article",
                "title": self._clean_text(title.text if title is not None else ""),
                "content": full_content,
                "url": link_url,
                "author": author_name,
                "author_url": "",
                "score": 0,
                "score_type": "",
                "tags": [feed_name],
                "created_at": published.text if published is not None else "",
                "has_full_content": len(full_content) > 500,
                "raw": {"feed": feed_name},
            })
        
        return items
    
    def _parse_generic(self, root: ET.Element, feed_name: str) -> list[dict]:
        """Generic XML parsing fallback"""
        items = []
        for elem in root.iter():
            if elem.tag.lower() in ("item", "entry"):
                title = ""
                link = ""
                for child in elem:
                    tag_name = child.tag.lower().split("}")[-1]
                    if tag_name == "title":
                        title = child.text or ""
                    elif tag_name == "link":
                        link = child.get("href", "") or child.text or ""
                
                if title:
                    items.append({
                        "id": f"{feed_name}_{_stable_hash(link or title)}",
                        "type": "article",
                        "title": self._clean_text(title),
                        "content": "",
                        "url": link,
                        "author": feed_name,
                        "author_url": "",
                        "score": 0,
                        "score_type": "",
                        "tags": [feed_name],
                        "raw": {"feed": feed_name},
                    })
        return items
    
    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        return unescape(text).strip()
    
    def _clean_html(self, html: str) -> str:
        if not html:
            return ""
        clean = re.sub(r'<[^>]+>', '', unescape(html))
        return ' '.join(clean.split())
