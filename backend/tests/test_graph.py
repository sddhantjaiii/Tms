import httpx
import pytest
from app.services import graph

def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler), base_url=graph.GRAPH)

def test_list_recent_transcripts_parses(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "calendarView" in url:
            return httpx.Response(200, json={"value": [{
                "subject": "Standup", "start": {"dateTime": "2026-06-13T09:00:00"},
                "isOnlineMeeting": True, "onlineMeeting": {"joinUrl": "https://x/join"}}]})
        if "onlineMeetings?$filter" in url:
            return httpx.Response(200, json={"value": [{"id": "meet-1"}]})
        if url.endswith("/transcripts"):
            return httpx.Response(200, json={"value": [{"id": "tr-1", "createdDateTime": "2026-06-13T10:00:00Z"}]})
        return httpx.Response(404, json={})
    monkeypatch.setattr(graph, "_http", lambda token: _client(handler))
    items = graph.list_recent_transcripts("tok", days=3)
    assert items and items[0]["subject"] == "Standup"
    assert items[0]["meetingId"] == "meet-1" and items[0]["transcriptId"] == "tr-1"

def test_fetch_transcript_text_converts_vtt(monkeypatch):
    vtt = "WEBVTT\n\n1\n00:00:01.000 --> 00:00:03.000\n<v Saket>Did the eval suite.</v>\n"
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=vtt)
    monkeypatch.setattr(graph, "_http", lambda token: _client(handler))
    text = graph.fetch_transcript_text("tok", "meet-1", "tr-1")
    assert text == "Saket: Did the eval suite."
