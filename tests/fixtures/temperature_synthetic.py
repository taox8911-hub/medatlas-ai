"""Synthetic vital-sign chart fixture for Phase 4 tests.

The chart contains a legend, a 13-column grid, temperature/pulse/respiration/pain
curves and printed dates. Values are deterministic and known to the tests.
"""

from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont

COLORS = {
    "temperature": (35, 100, 205),
    "pulse": (220, 40, 40),
    "respiration": (30, 155, 75),
    "pain": (155, 65, 205),
}

TEMPERATURES = [37.0, 37.2, 37.5, 38.1, 38.4, 38.0, 37.6, 37.3, 37.1, 36.9, 36.8, 36.9, 37.0]
PULSE = [78, 82, 88, 96, 102, 94, 86, 80, 76, 72, 70, 72, 75]
RESPIRATION = [18, 19, 20, 22, 24, 21, 19, 18, 17, 16, 16, 17, 18]
PAIN = [0, 0, 1, 2, 3, 2, 1, 1, 0, 0, 0, 0, 0]


@dataclass
class SyntheticChart:
    png: bytes
    width: int
    height: int
    chart_bbox: list[int]
    temperatures: list[float]
    pulse: list[int]
    respiration: list[int]
    pain: list[int]
    timestamps: list[str]
    blood_pressure: list[dict]
    measurement_type: str


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    names = ["arialbd.ttf", "arial.ttf"] if bold else ["arial.ttf"]
    for candidate in (
        *[f"C:/Windows/Fonts/{name}" for name in names],
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
        if bold
        else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def build_temperature_chart(
    *,
    start_date: str = "2026-01-01",
    start_hour: int = 8,
    measurement_type: str = "axillary",
    temperature_label: str = "Axillary Temp",
) -> SyntheticChart:
    width, height = 2200, 1300
    chart = [320, 180, 2050, 1050]
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    x0, y0, x1, y1 = chart
    columns = 13
    grid_color = (175, 175, 175)
    for index in range(columns):
        x = round(x0 + (x1 - x0) * index / (columns - 1))
        draw.line([(x, y0), (x, y1)], fill=grid_color, width=1)
    temp_rows = 8
    for index in range(temp_rows):
        y = round(y0 + (y1 - y0) * index / (temp_rows - 1))
        draw.line([(x0, y), (x1, y)], fill=grid_color, width=1)
        value = 42 - index
        draw.text((x0 - 55, y - 12), str(value), fill=(20, 20, 20), font=_font(24))
    draw.rectangle(chart, outline=(20, 20, 20), width=2)

    legend = [
        ("temperature", COLORS["temperature"], temperature_label),
        ("pulse", COLORS["pulse"], "Pulse"),
        ("respiration", COLORS["respiration"], "Respiration"),
        ("pain", COLORS["pain"], "Pain"),
    ]
    for index, (_key, color, label) in enumerate(legend):
        lx = 330 + index * 450
        draw.line([(lx, 80), (lx + 55, 80)], fill=color, width=6)
        draw.ellipse([(lx + 20, 70), (lx + 40, 90)], fill=color)
        draw.text((lx + 70, 62), label, fill=(10, 10, 10), font=_font(28, bold=True))

    timestamps: list[str] = []
    for index in range(columns):
        x = round(x0 + (x1 - x0) * index / (columns - 1))
        hour = start_hour + index * 4
        day_offset = hour // 24
        hour_in_day = hour % 24
        year, month, day = (int(part) for part in start_date.split("-"))
        import datetime

        date = datetime.date(year, month, day) + datetime.timedelta(days=day_offset)
        timestamp = f"{date.isoformat()} {hour_in_day:02d}:00"
        timestamps.append(timestamp)
        if index % 2 == 0:
            draw.text((x - 55, y1 + 18), timestamp, fill=(20, 20, 20), font=_font(20))

    def y_for(value: float, minimum: float, maximum: float) -> float:
        return y1 - (value - minimum) / (maximum - minimum) * (y1 - y0)

    series_specs = [
        ("temperature", TEMPERATURES, 35.0, 42.0, "circle"),
        ("pulse", PULSE, 40.0, 140.0, "square"),
        ("respiration", RESPIRATION, 10.0, 40.0, "triangle"),
        ("pain", PAIN, 0.0, 10.0, "diamond"),
    ]
    columns_x = [round(x0 + (x1 - x0) * index / (columns - 1)) for index in range(columns)]
    for key, values, minimum, maximum, marker in series_specs:
        color = COLORS[key]
        points = [
            (x, y_for(float(value), minimum, maximum))
            for x, value in zip(columns_x, values, strict=True)
        ]
        draw.line(points, fill=color, width=3)
        for x, y in points:
            if marker == "circle":
                draw.ellipse([(x - 7, y - 7), (x + 7, y + 7)], fill=color)
            elif marker == "square":
                draw.rectangle([(x - 6, y - 6), (x + 6, y + 6)], fill=color)
            elif marker == "triangle":
                draw.polygon([(x, y - 8), (x - 7, y + 6), (x + 7, y + 6)], fill=color)
            else:
                draw.polygon([(x, y - 8), (x + 8, y), (x, y + 8), (x - 8, y)], fill=color)

    draw.text((x0, y1 + 55), "BP 122/78 at 08:00", fill=(10, 10, 10), font=_font(22))
    draw.text((columns_x[8] - 90, y1 + 55), "BP 118/76 at 16:00", fill=(10, 10, 10), font=_font(22))
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return SyntheticChart(
        png=buffer.getvalue(),
        width=width,
        height=height,
        chart_bbox=chart,
        temperatures=TEMPERATURES,
        pulse=PULSE,
        respiration=RESPIRATION,
        pain=PAIN,
        timestamps=timestamps,
        blood_pressure=[
            {"systolic": 122, "diastolic": 78, "timestamp": timestamps[0]},
            {"systolic": 118, "diastolic": 76, "timestamp": timestamps[8]},
        ],
        measurement_type=measurement_type,
    )
