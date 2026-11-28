"""Synthetic Chinese-hospital vital-sign chart for Phase 4.1 tests.

Mimics the 7-day / 6-slot layout: three left axes, red day separators, bottom
symbol legend and blood-pressure row. Values are deterministic and synthetic.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

TEMPS = [36.2, 36.5, 36.4, 36.3, 36.6, 36.8, 37.0, 37.2, 37.5, 37.3, 37.1, 36.9] * 3 + [
    36.8,
    36.7,
    36.6,
    36.5,
    36.4,
    36.3,
]
PULSES = [82, 86, 88, 84, 90, 92, 96, 100, 98, 94, 90, 88] * 3 + [86, 84, 82, 80, 82, 84]
RESPS = [18, 19, 18, 17, 19, 20, 21, 22, 20, 19, 18, 18] * 3 + [17, 17, 16, 16, 17, 18]
PAINS = [0, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0] * 3 + [0, 0, 1, 0, 0, 0]


@dataclass
class SyntheticHospitalChart:
    png: bytes
    columns: int
    temperatures: list[float]
    pulses: list[float]
    respirations: list[float]
    pains: list[int]


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    name = "arialbd.ttf" if bold else "arial.ttf"
    for candidate in (
        f"C:/Windows/Fonts/{name}",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def build_hospital_chart() -> SyntheticHospitalChart:
    width, height = 1900, 1450
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    x0, x1 = 350, 1750
    y0, y1 = 160, 850
    columns = 42
    xs = [round(x0 + (x1 - x0) * index / (columns - 1)) for index in range(columns)]
    grid = (180, 180, 180)
    for x in xs:
        draw.line([(x, y0), (x, y1)], fill=grid, width=1)
    for index in range(18):
        y = round(y0 + (y1 - y0) * index / 17)
        draw.line([(x0, y), (x1, y)], fill=grid, width=1)

    def temp_y(value: float) -> float:
        return y1 - (value - 34.0) / (41.0 - 34.0) * (y1 - y0)

    def pulse_y(value: float) -> float:
        return y1 - (value - 20.0) / (160.0 - 20.0) * (y1 - y0)

    def resp_y(value: float) -> float:
        return y1 - (value - 10.0) / (70.0 - 10.0) * (y1 - y0)

    def pain_y(value: float) -> float:
        return 1080 - value / 10.0 * 180

    # Left axes: respiration, pulse, temperature.
    for value in range(10, 71, 10):
        draw.text((130, resp_y(value) - 10), str(value), fill="black", font=_font(20))
    for value in range(20, 161, 20):
        draw.text((210, pulse_y(value) - 10), str(value), fill="black", font=_font(20))
    for value in range(34, 42):
        draw.text((290, temp_y(value) - 10), str(value), fill="black", font=_font(20))
    for value in range(0, 11, 2):
        draw.text((70, pain_y(value) - 10), str(value), fill="black", font=_font(22))

    blue = (0, 0, 255)
    red = (240, 0, 0)
    pain_blue = (56, 65, 205)
    # Temperature X markers + line.
    temp_points = [(x, temp_y(value)) for x, value in zip(xs, TEMPS, strict=True)]
    draw.line(temp_points, fill=blue, width=2)
    for x, y in temp_points:
        draw.line([(x - 6, y - 6), (x + 6, y + 6)], fill=blue, width=3)
        draw.line([(x - 6, y + 6), (x + 6, y - 6)], fill=blue, width=3)
    # Pulse filled circles.
    pulse_points = [(x, pulse_y(value)) for x, value in zip(xs, PULSES, strict=True)]
    draw.line(pulse_points, fill=red, width=2)
    for x, y in pulse_points:
        draw.ellipse([(x - 5, y - 5), (x + 5, y + 5)], fill=red)
    # Respiration black dots.
    resp_points = [(x, resp_y(value)) for x, value in zip(xs, RESPS, strict=True)]
    draw.line(resp_points, fill="black", width=2)
    for x, y in resp_points:
        draw.ellipse([(x - 5, y - 5), (x + 5, y + 5)], fill="black")
    # Pain P characters at baseline.
    for x, value in zip(xs, PAINS, strict=True):
        draw.text((x - 5, pain_y(value) - 18), "P", fill=pain_blue, font=_font(20, bold=True))

    # Dates/header and legend.
    draw.text((100, 50), "2026-03-25", fill="black", font=_font(26, bold=True))
    draw.text((100, 100), "Synthetic hospital vital-sign chart", fill="black", font=_font(20))
    legend_y = 1230
    draw.text((150, legend_y), "Axillary", fill="black", font=_font(24))
    draw.line([(300, legend_y + 10), (330, legend_y + 10)], fill=blue, width=3)
    draw.line([(305, legend_y), (325, legend_y + 20)], fill=blue, width=3)
    draw.line([(305, legend_y + 20), (325, legend_y)], fill=blue, width=3)
    draw.text((420, legend_y), "Pulse", fill="black", font=_font(24))
    draw.ellipse([(520, legend_y + 5), (535, legend_y + 20)], fill=red)
    draw.text((620, legend_y), "Respiration", fill="black", font=_font(24))
    draw.ellipse([(770, legend_y + 5), (785, legend_y + 20)], fill="black")
    draw.text((880, legend_y), "Pain", fill="black", font=_font(24))
    draw.text((960, legend_y), "P", fill=pain_blue, font=_font(24, bold=True))
    draw.text((x0, 1320), "BP 120/80,118/76", fill="black", font=_font(22))

    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return SyntheticHospitalChart(
        png=buffer.getvalue(),
        columns=columns,
        temperatures=TEMPS,
        pulses=PULSES,
        respirations=RESPS,
        pains=PAINS,
    )
