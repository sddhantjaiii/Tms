import re


def vtt_to_text(vtt: str) -> str:
    out: list[str] = []
    last_speaker = ""
    for line in vtt.splitlines():
        if not line.strip():
            continue
        if re.match(r"^WEBVTT", line, re.I) or "-->" in line:
            continue
        if re.match(r"^\d+$", line.strip()) or re.match(r"^(NOTE|STYLE|REGION)\b", line):
            continue
        m = re.match(r"<v\s+([^>]+)>(.*?)(</v>)?$", line, re.I)
        if m:
            speaker = m.group(1).strip()
            text = re.sub(r"<[^>]+>", "", m.group(2)).strip()
            if not text:
                continue
            if speaker == last_speaker and out:
                out[-1] += " " + text
            else:
                out.append(f"{speaker}: {text}")
                last_speaker = speaker
        else:
            text = re.sub(r"<[^>]+>", "", line).strip()
            if text:
                out.append(text)
            last_speaker = ""
    return "\n".join(out)
