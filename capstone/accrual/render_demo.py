"""Render a narrated synthetic capstone walkthrough with FFmpeg and libflite."""

import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from capstone.accrual.service import DATA, CloseRequest, close

SECTIONS = (
    (
        "The close decision",
        "Delivered freight can be payable before an invoice arrives.",
        "Finance needs an as-of estimate for month end. If you use December invoices, November can be understated.",
    ),
    (
        "Evidence cutoff",
        "Shipment revision | observed date | bill of lading | rate card",
        "We take the latest shipment revision observed by close. Deliveries without enough rate evidence go to manual review.",
    ),
    (
        "Synthetic November close",
        (
            "Proposed accrual: USD {total}\nA-1001: November revision 1; December invoice excluded\n"
            "A-1003: rate evidence missing; manual review"
        ),
        (
            "The preview proposes one thousand fifty dollars and five cents. Case A one thousand one uses November revision one. "
            "The December invoice is out of scope. Case A one thousand three requires manual review."
        ),
    ),
    (
        "Finance sign-off",
        "Operations corrects source records. Finance approves and posts.",
        "The preview keeps the source evidence attached. Measure review time and false clearances before a sponsor decides to expand.",
    ),
)


def render(output):
    result = close(CloseRequest.model_validate_json(DATA.read_text()))
    with TemporaryDirectory() as folder:
        work = Path(folder)
        for i, (title, content, narration) in enumerate(SECTIONS):
            (work / "title.txt").write_text(title)
            (work / "content.txt").write_text(content.format(total=result["proposed_usd"]))
            (work / "voice.txt").write_text(narration)
            visual = (
                "color=c=0x122b36:s=1280x720:r=24,"
                "drawbox=x=60:y=80:w=1160:h=3:color=0x66d4c1:t=fill,"
                "drawtext=textfile=title.txt:fontsize=52:fontcolor=white:x=60:y=132,"
                "drawtext=textfile=content.txt:fontsize=30:fontcolor=0xd3f4ed:x=60:y=245:line_spacing=16,"
                "drawtext=text='LSK | SYNTHETIC CAPSTONE WALKTHROUGH':fontsize=18:fontcolor=0x66d4c1:x=60:y=650"
            )
            subprocess.run(
                [
                    "ffmpeg",
                    "-v",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    visual,
                    "-f",
                    "lavfi",
                    "-i",
                    "flite=textfile=voice.txt:voice=slt",
                    "-shortest",
                    "-c:v",
                    "libx264",
                    "-pix_fmt",
                    "yuv420p",
                    "-c:a",
                    "aac",
                    f"slide-{i}.mp4",
                ],
                cwd=work,
                check=True,
            )
        (work / "concat.txt").write_text("".join(f"file slide-{i}.mp4\n" for i in range(len(SECTIONS))))
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                "concat.txt",
                "-c",
                "copy",
                "-movflags",
                "+faststart",
                str(output.resolve()),
            ],
            cwd=work,
            check=True,
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    render(args.output)
