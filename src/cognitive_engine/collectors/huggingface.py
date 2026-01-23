"""Hugging Face Daily Papers collector"""
from datetime import datetime, timedelta
from .base import BaseCollector

HF_API = "https://huggingface.co/api/daily_papers"


class HuggingFaceCollector(BaseCollector):
    name = "huggingface"
    
    async def collect(self) -> list[dict]:
        # Support date_offset for delayed content
        date_offset = self.config.get("date_offset", 0)
        if not self.date_from and not self.date_to and date_offset:
            target_date = datetime.now() + timedelta(days=date_offset)
            self.date_from = target_date.strftime("%Y-%m-%d")
            self.date_to = target_date.strftime("%Y-%m-%d")
        
        try:
            data = await self.http.get_json(HF_API)
            results = []
            
            for item in data:
                paper = item.get("paper", {})
                paper_id = paper.get("id", "")
                if not paper_id:
                    continue
                
                authors = [a.get("name", "") for a in paper.get("authors", [])[:5]]
                
                results.append({
                    "id": f"hf_{paper_id}",
                    "type": "paper",
                    "title": paper.get("title", ""),
                    "content": paper.get("summary", ""),
                    "url": f"https://huggingface.co/papers/{paper_id}",
                    "author": ", ".join(authors) + ("..." if len(paper.get("authors", [])) > 5 else ""),
                    "author_url": "",
                    "score": item.get("numUpvotes", 0),
                    "score_type": "upvotes",
                    "tags": ["huggingface", "daily-papers"],
                    "created_at": paper.get("publishedAt", ""),
                    "raw": {
                        "arxiv_id": paper_id,
                        "arxiv_url": f"https://arxiv.org/abs/{paper_id}",
                        "comments": item.get("numComments", 0),
                        "submitter": item.get("submittedBy", {}).get("fullname", ""),
                    },
                })
            
            results = self.filter_by_date_range(results)
            return [self.normalize(r) for r in results]
        except Exception as e:
            print(f"[huggingface] Error: {e}")
            return []
