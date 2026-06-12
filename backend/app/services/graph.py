import httpx
from urllib.parse import quote
from app.services.vtt import vtt_to_text

GRAPH = "https://graph.microsoft.com/v1.0"


def _http(token: str) -> httpx.Client:
    return httpx.Client(base_url=GRAPH, headers={"Authorization": f"Bearer {token}"},
                        timeout=30.0)


def list_recent_transcripts(token: str, days: int = 3) -> list[dict]:
    from datetime import datetime, timedelta, timezone
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=days)
    out: list[dict] = []
    with _http(token) as c:
        ev = c.get("/me/calendarView", params={
            "startDateTime": start.isoformat(), "endDateTime": end.isoformat(),
            "$select": "subject,start,isOnlineMeeting,onlineMeeting",
            "$orderby": "start/dateTime desc", "$top": 25})
        ev.raise_for_status()
        for e in ev.json().get("value", []):
            join = (e.get("onlineMeeting") or {}).get("joinUrl")
            if not e.get("isOnlineMeeting") or not join:
                continue
            try:
                # keep $filter literal (Graph requires it) but percent-encode the
                # value — real Teams joinUrls carry ?context={...} whose braces/quotes
                # would otherwise corrupt the query string
                filter_val = quote(f"JoinWebUrl eq '{join}'", safe="")
                mr = c.get(f"/me/onlineMeetings?$filter={filter_val}")
                mr.raise_for_status()
                meeting = (mr.json().get("value") or [None])[0]
                if not meeting:
                    continue
                tr = c.get(f"/me/onlineMeetings/{meeting['id']}/transcripts")
                tr.raise_for_status()
                for t in tr.json().get("value", []):
                    out.append({"subject": e.get("subject") or "Teams meeting",
                                "start": e["start"]["dateTime"], "meetingId": meeting["id"],
                                "transcriptId": t["id"], "createdDateTime": t.get("createdDateTime")})
            except httpx.HTTPError:
                continue
    return out


def fetch_transcript_text(token: str, meeting_id: str, transcript_id: str) -> str:
    with _http(token) as c:
        r = c.get(f"/me/onlineMeetings/{meeting_id}/transcripts/{transcript_id}/content",
                  params={"$format": "text/vtt"})
        r.raise_for_status()
        return vtt_to_text(r.text)


def exchange_code(token_endpoint: str, client_id: str, client_secret: str,
                  code: str, redirect_uri: str) -> dict:
    with httpx.Client(timeout=30.0) as c:
        r = c.post(token_endpoint, data={
            "client_id": client_id, "client_secret": client_secret,
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": redirect_uri,
            "scope": "openid profile email offline_access User.Read Calendars.Read "
                     "OnlineMeetings.Read OnlineMeetingTranscript.Read.All"})
        r.raise_for_status()
        return r.json()


def refresh_token(token_endpoint: str, client_id: str, client_secret: str,
                  refresh: str) -> dict:
    with httpx.Client(timeout=30.0) as c:
        r = c.post(token_endpoint, data={
            "client_id": client_id, "client_secret": client_secret,
            "grant_type": "refresh_token", "refresh_token": refresh})
        r.raise_for_status()
        return r.json()
