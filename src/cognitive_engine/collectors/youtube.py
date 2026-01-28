"""YouTube collector - uses YouTube Data API + TranscriptAPI"""
import os
import asyncio
from datetime import datetime, timedelta
from .base import BaseCollector

YOUTUBE_API_BASE = "https://www.googleapis.com/youtube/v3"
TRANSCRIPT_API_URL = "https://transcriptapi.com/api/v2/youtube/transcript"


class YouTubeCollector(BaseCollector):
    name = "youtube"
    
    def __init__(self, config: dict, http, settings: dict | None = None):
        super().__init__(config, http, settings)
        self.api_key = (settings or {}).get("youtube_api_key", "") or os.environ.get("YOUTUBE_API_KEY", "")
        self.transcript_api_key = (settings or {}).get("transcript_api_key", "") or os.environ.get("TRANSCRIPT_API_KEY", "")
    
    async def collect(self) -> list[dict]:
        if not self.api_key:
            print("[youtube] No YouTube API key configured, skipping")
            return []
        
        # YouTube videos may have delay, support date_offset config
        date_offset = self.config.get("date_offset", 0)
        if not self.date_from and not self.date_to and date_offset:
            target_date = datetime.now() + timedelta(days=date_offset)
            self.date_from = target_date.strftime("%Y-%m-%d")
            self.date_to = target_date.strftime("%Y-%m-%d")
        
        results = []
        
        for channel in self.config.get("channels", []):
            channel_id = channel.get("id", "")
            channel_name = channel.get("name", "")
            if not channel_id:
                continue
            
            videos = await self._get_channel_videos(channel_id, channel_name)
            results.extend(videos)
        
        # Apply date range filter
        results = self.filter_by_date_range(results)
        
        # Fetch transcripts concurrently
        if self.transcript_api_key and results:
            transcript_tasks = [self._get_transcript(v["id"]) for v in results]
            transcripts = await asyncio.gather(*transcript_tasks, return_exceptions=True)
            
            for video, transcript in zip(results, transcripts):
                if isinstance(transcript, str) and transcript:
                    video["transcript"] = transcript
                    video["has_transcript"] = True
                else:
                    video["has_transcript"] = False
        
        return [self.normalize(r) for r in results]
    
    def normalize(self, item: dict) -> dict:
        base = super().normalize(item)
        if item.get("transcript"):
            base["content"] = item["transcript"]
            base["has_transcript"] = True
        else:
            base["has_transcript"] = item.get("has_transcript", False)
        return base
    
    async def _get_channel_videos(self, channel_id: str, channel_name: str, limit: int = 200) -> list[dict]:
        """Get recent videos from a channel with pagination support"""
        try:
            # Get uploads playlist ID
            url = f"{YOUTUBE_API_BASE}/channels?part=contentDetails&id={channel_id}&key={self.api_key}"
            data = await self.http.get_json(url)

            items = data.get("items", [])
            if not items:
                return []

            uploads_id = items[0].get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads", "")
            if not uploads_id:
                return []

            # Get videos from uploads playlist with pagination
            videos = []
            next_page_token = None
            max_results_per_page = 50  # YouTube API max

            # Calculate cutoff date if date_from is set (for efficiency)
            cutoff_date = None
            if self.date_from:
                from ..utils.storage import parse_date
                cutoff_date = parse_date(self.date_from)

            while len(videos) < limit:
                url = f"{YOUTUBE_API_BASE}/playlistItems?part=snippet&playlistId={uploads_id}&maxResults={max_results_per_page}&key={self.api_key}"
                if next_page_token:
                    url += f"&pageToken={next_page_token}"

                data = await self.http.get_json(url)

                for item in data.get("items", []):
                    snippet = item.get("snippet", {})
                    video_id = snippet.get("resourceId", {}).get("videoId", "")
                    published_at = snippet.get("publishedAt", "")

                    # Check if we've gone past the cutoff date
                    if cutoff_date and published_at:
                        from ..utils.storage import parse_date
                        video_date = parse_date(published_at)
                        if video_date and video_date < cutoff_date:
                            # Stop pagination if we've gone past the date range
                            return videos

                    videos.append({
                        "id": video_id,
                        "type": "video",
                        "title": snippet.get("title", ""),
                        "content": snippet.get("description", "")[:500],
                        "url": f"https://youtube.com/watch?v={video_id}",
                        "author": channel_name,
                        "author_url": f"https://youtube.com/channel/{channel_id}",
                        "score": 0,
                        "score_type": "views",
                        "tags": [channel_name],
                        "created_at": published_at,
                        "raw": {"channel_id": channel_id},
                    })

                # Check if there are more pages
                next_page_token = data.get("nextPageToken")
                if not next_page_token:
                    break

            return videos
        except Exception as e:
            print(f"[youtube] Error getting videos for {channel_name}: {e}")
            return []
    
    async def _get_transcript(self, video_id: str) -> str | None:
        """Fetch transcript using TranscriptAPI"""
        if not self.transcript_api_key:
            return None
        
        try:
            import urllib.parse
            params = urllib.parse.urlencode({
                "video_url": video_id,
                "format": "text",
                "include_timestamp": "false",
            })
            url = f"{TRANSCRIPT_API_URL}?{params}"
            
            data = await self.http.get_json(url, headers={
                "Authorization": f"Bearer {self.transcript_api_key}"
            })
            return data.get("transcript", "")
        except Exception as e:
            # Transcripts may not be available for all videos
            return None
