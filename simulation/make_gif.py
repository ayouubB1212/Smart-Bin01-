"""Draws media/smart_bin_demo.gif: the demo video next to what each firmware does.

Run:  python simulation/make_gif.py            (needs g++, matplotlib and opencv-python)
"""
import cv2
from matplotlib import font_manager
from PIL import Image, ImageDraw, ImageFont

from run_demo import BOTTLE_ARRIVES, ROOT, frames, replay

FPS, SECONDS = 10, 14.2
DARK, PANEL, WHITE, GREY = "#0d1117", "#161b22", "#ffffff", "#8b949e"
GREEN, ORANGE, BLUE = "#2da44e", "#d9730d", "#1f5fbf"


def font(size, name="DejaVu Sans"):
    return ImageFont.truetype(font_manager.findfont(name), size)


def value_at(events, kind, time, default):
    """The last value of this kind of event before `time`."""
    return ([v for t, k, v in events if k == kind and t <= time] or [default])[-1]


def panel(draw, top, title, events, time):
    draw.rounded_rectangle((475, top, 785, top + 125), 8, fill=PANEL)
    draw.text((490, top + 8), title, WHITE, font(13))
    draw.rounded_rectangle((490, top + 34, 642, top + 80), 4, fill=BLUE)
    for row, text in enumerate(value_at(events, "LCD", time, "Ready|").split("|")):
        draw.text((497, top + 38 + 19 * row), text, WHITE, font(13, "DejaVu Sans Mono"))
    for row, (kind, on, name, color) in enumerate([("DOOR", "open", "door", GREEN), ("MOTOR", "on", "motor", ORANGE)]):
        value = value_at(events, kind, time, "closed" if kind == "DOOR" else "off")
        y = top + 38 + 22 * row
        draw.ellipse((655, y, 669, y + 14), fill=color if value == on else "#30363d")
        draw.text((677, y - 1), f"{name} {value}", WHITE if value == on else GREY, font(12))
    actions = [t for t, k, v in events if (k, v) in (("DOOR", "open"), ("MOTOR", "on")) and t <= time]
    tape, bottle = any(t < BOTTLE_ARRIVES for t in actions), any(t >= BOTTLE_ARRIVES for t in actions)
    done = ["tape (wrong)"] * tape + ["bottle"] * bottle
    draw.text((490, top + 96), "reacted to: " + (", ".join(done) or "nothing yet"), ORANGE if tape else GREY, font(12))


if __name__ == "__main__":
    old, _ = replay("SmartBin_Controller", use_camera=False)
    new, _ = replay("SmartBin_Vision", use_camera=True)
    scores, video, pictures = frames(), cv2.VideoCapture(str(ROOT / "media" / "vision_demo.mp4")), []
    photos = [cv2.resize(cv2.cvtColor(video.read()[1], cv2.COLOR_BGR2RGB), (440, 330)) for _ in scores]
    for i in range(int(SECONDS * FPS)):
        time = i / FPS
        number = min(int(time * 60), len(scores) - 1)          # the video has 60 frames per second
        image = Image.new("RGB", (800, 390), DARK)
        image.paste(Image.fromarray(photos[number]), (20, 20))
        draw = ImageDraw.Draw(image)
        draw.text((20, 354), "Real video (June 2025, boxes included) and real firmware.", GREY, font(10))
        draw.text((20, 368), "Simulated: Arduino, sensors, and the bottle that falls in.", GREY, font(10))
        score = round(100 * scores[number][1])
        draw.text((475, 18), f"YOLO11n confidence: {score} %", WHITE, font(13))
        draw.rounded_rectangle((475, 42, 785, 52), 5, fill="#30363d")
        if score:
            draw.rectangle((475, 42, 475 + 3.1 * score, 52), fill=GREEN if score >= 70 else ORANGE)
        draw.line((692, 38, 692, 56), WHITE, 2)                # 70 %
        panel(draw, 70, "OLD CODE: sensors only", old, time)
        panel(draw, 210, "NEW CODE: camera + sensors", new, time)
        pictures.append(image)
    sample = Image.new("RGB", (800, 390 * 3))                  # one list of colors for the whole GIF
    for row, i in enumerate((5, 35, 105)):                     # tape, green light, orange light
        sample.paste(pictures[i], (0, 390 * row))
    colors = sample.quantize(128)
    pictures = [p.quantize(palette=colors, dither=Image.Dither.NONE) for p in pictures]
    pictures[0].save(ROOT / "media" / "smart_bin_demo.gif", save_all=True, append_images=pictures[1:],
                     duration=1000 // FPS, loop=0)
    print("Saved media/smart_bin_demo.gif")
