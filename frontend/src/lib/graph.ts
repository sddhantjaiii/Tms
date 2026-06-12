/**
 * Microsoft Graph helpers for pulling Teams meeting transcripts.
 *
 * Uses the signed-in user's delegated token (scopes requested at sign-in:
 * Calendars.Read, OnlineMeetings.Read, OnlineMeetingTranscript.Read.All).
 * The transcript scope requires one-time admin consent in Entra ID.
 */

const GRAPH = "https://graph.microsoft.com/v1.0";

async function g<T>(token: string, path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${GRAPH}${path}`, {
    ...init,
    headers: {
      Authorization: `Bearer ${token}`,
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Graph ${res.status} on ${path}: ${body.slice(0, 300)}`);
  }
  return res.json() as Promise<T>;
}

export type TeamsMeetingTranscript = {
  subject: string;
  start: string; // ISO
  meetingId: string;
  transcriptId: string;
  createdDateTime: string;
};

/** List transcripts from the user's online meetings in the past `days` days. */
export async function listRecentTranscripts(
  token: string,
  days = 3
): Promise<TeamsMeetingTranscript[]> {
  const end = new Date();
  const start = new Date(Date.now() - days * 24 * 3600 * 1000);

  const events = await g<{
    value: {
      subject: string;
      start: { dateTime: string };
      isOnlineMeeting?: boolean;
      onlineMeeting?: { joinUrl?: string };
    }[];
  }>(
    token,
    `/me/calendarView?startDateTime=${start.toISOString()}&endDateTime=${end.toISOString()}` +
      `&$select=subject,start,isOnlineMeeting,onlineMeeting&$orderby=start/dateTime desc&$top=25`
  );

  const out: TeamsMeetingTranscript[] = [];
  for (const ev of events.value) {
    const joinUrl = ev.onlineMeeting?.joinUrl;
    if (!ev.isOnlineMeeting || !joinUrl) continue;
    try {
      const meetings = await g<{ value: { id: string }[] }>(
        token,
        `/me/onlineMeetings?$filter=JoinWebUrl eq '${encodeURIComponent(joinUrl)}'`
      );
      const meeting = meetings.value[0];
      if (!meeting) continue;
      const transcripts = await g<{
        value: { id: string; createdDateTime: string }[];
      }>(token, `/me/onlineMeetings/${meeting.id}/transcripts`);
      for (const t of transcripts.value) {
        out.push({
          subject: ev.subject || "Teams meeting",
          start: ev.start.dateTime,
          meetingId: meeting.id,
          transcriptId: t.id,
          createdDateTime: t.createdDateTime,
        });
      }
    } catch {
      // Skip meetings we can't access (not organizer/attendee, consent missing, etc.)
      continue;
    }
  }
  return out;
}

/** Download a transcript's content as plain text (VTT parsed). */
export async function fetchTranscriptText(
  token: string,
  meetingId: string,
  transcriptId: string
): Promise<string> {
  const res = await fetch(
    `${GRAPH}/me/onlineMeetings/${meetingId}/transcripts/${transcriptId}/content?$format=text/vtt`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Graph transcript fetch failed (${res.status}): ${body.slice(0, 300)}`);
  }
  return vttToText(await res.text());
}

/** Convert WebVTT into "Speaker: text" lines, merging consecutive cues. */
export function vttToText(vtt: string): string {
  const lines = vtt.split(/\r?\n/);
  const out: string[] = [];
  let lastSpeaker = "";
  for (const line of lines) {
    if (!line.trim()) continue;
    if (/^WEBVTT/i.test(line)) continue;
    if (/-->/.test(line)) continue;
    if (/^\d+$/.test(line.trim())) continue;
    if (/^(NOTE|STYLE|REGION)\b/.test(line)) continue;
    // Teams cues look like <v Speaker Name>text</v>
    const m = line.match(/<v\s+([^>]+)>(.*?)(<\/v>)?$/i);
    if (m) {
      const speaker = m[1].trim();
      const text = m[2].replace(/<[^>]+>/g, "").trim();
      if (!text) continue;
      if (speaker === lastSpeaker && out.length) {
        out[out.length - 1] += " " + text;
      } else {
        out.push(`${speaker}: ${text}`);
        lastSpeaker = speaker;
      }
    } else {
      const text = line.replace(/<[^>]+>/g, "").trim();
      if (text) out.push(text);
      lastSpeaker = "";
    }
  }
  return out.join("\n");
}
