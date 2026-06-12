from app.services.vtt import vtt_to_text

SAMPLE = """WEBVTT

1
00:00:01.000 --> 00:00:03.000
<v Siddhant Jaiswal>Good morning team.</v>

2
00:00:03.500 --> 00:00:05.000
<v Siddhant Jaiswal>Let's start.</v>

3
00:00:05.500 --> 00:00:08.000
<v Saket Thakur>Finished the eval suite yesterday.</v>
"""

def test_vtt_merges_consecutive_speakers():
    out = vtt_to_text(SAMPLE)
    assert out.splitlines() == [
        "Siddhant Jaiswal: Good morning team. Let's start.",
        "Saket Thakur: Finished the eval suite yesterday.",
    ]

def test_plain_text_passthrough_lines():
    out = vtt_to_text("WEBVTT\n\nNOTE something\n\nJust a plain line")
    assert out == "Just a plain line"
