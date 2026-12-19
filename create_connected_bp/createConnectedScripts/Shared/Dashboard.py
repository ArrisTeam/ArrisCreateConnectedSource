# -*- coding: utf-8 -*-

import math

DASHBOARD = "create_connected:dashboard"
COMPONENT = "CreateConnectedDashboardComponent"
DISPLAY_TARGET = "create_connected:dashboard"
OPEN_STATE = "create_connected:open"

LINES = 4
LINE_HEIGHT = 10
MAX_LINE_WIDTH = 90
TARGET_ROWS, TARGET_WIDTH = 4, 15
STATUS_SEPARATOR = u"   "
LAZY_TICK = 4
CYCLE_INTERVAL = 40
RENEW_TICKS = 16
SEAT_RANGE_SQ = 1.2
ACTIVATE_HUD = u"正在向玩家HUD发送信息"
DEACTIVATE_HUD = u"停止向玩家HUD发送信息"

FACINGS = {"north": 2, "south": 3, "west": 4, "east": 5}
OFFSETS = {2: (0, 0, -1), 3: (0, 0, 1), 4: (-1, 0, 0), 5: (1, 0, 0)}
HORIZONTAL_ORDER = (2, 5, 3, 4)
_HORIZONTAL_ANGLE = {3: 0.0, 4: -90.0, 2: 180.0, 5: -270.0}

DYE_COLORS = {
    "white": (255, 255, 255), "orange": (255, 104, 31), "magenta": (255, 0, 255), "light_blue": (154, 192, 205),
    "yellow": (255, 255, 0), "lime": (191, 255, 0), "pink": (255, 105, 180), "gray": (128, 128, 128),
    "light_gray": (211, 211, 211), "cyan": (0, 255, 255), "purple": (160, 32, 240), "blue": (0, 0, 255),
    "brown": (139, 69, 19), "green": (0, 255, 0), "red": (255, 0, 0), "black": (0, 0, 0),
}
DYE_FORMAT = {
    "white": u"§f", "orange": u"§6", "magenta": u"§d", "light_blue": u"§b", "yellow": u"§e", "lime": u"§a", "pink": u"§d",
    "gray": u"§8", "light_gray": u"§7", "cyan": u"§3", "purple": u"§5", "blue": u"§9", "brown": u"§6", "green": u"§2",
    "red": u"§c", "black": u"§0",
}
GLOW_INK_SAC = "minecraft:glow_ink_sac"
INK_SAC = "minecraft:ink_sac"
NAME_TAG = "minecraft:name_tag"
CLIPBOARD = "create:clipboard"

TILT = -66.80141
TEXT_SCALE = 0.015625 * 0.52
SCREEN_ORIGIN = (0.5, 12 / 16.0, 9 / 16.0)
SCREEN_OFFSET = (0.0, 3.5 / 16, 0.15 / 16)
GLYPH_CENTER = 4.0
PIXELS_PER_BOARD_SCALE = 56.0


def dyeOf(itemName):
    if itemName.startswith("minecraft:") and itemName.endswith("_dye"):
        color = itemName[len("minecraft:"):-len("_dye")]
        return color if color in DYE_COLORS else None
    return None


def textColor(color, glowing):
    rgb = DYE_COLORS.get(color, DYE_COLORS["white"])
    factor = 1.0 if glowing else 0.4
    return tuple(int(channel * factor) / 255.0 for channel in rgb) + (1.0,)


def statusLine(lines, color):
    parts = [line for line in lines if line]
    if not parts:
        return None
    return DYE_FORMAT.get(color, u"§f") + STATUS_SEPARATOR.join(parts)


def stripFormatting(text):
    out, index = [], 0
    while index < len(text):
        if text[index] == u"§":
            index += 2
            continue
        out.append(text[index])
        index += 1
    return u"".join(out)


def truncated(text, width, limit=MAX_LINE_WIDTH):
    if width(text) <= limit:
        return text
    low, high = 0, len(text)
    while low < high:
        middle = (low + high + 1) // 2
        if width(text[:middle]) <= limit:
            low = middle
        else:
            high = middle - 1
    return text[:low]


def seatOf(pos, facing):
    dx, dy, dz = OFFSETS[facing]
    return (pos[0] + dx, pos[1] + dy, pos[2] + dz)


def oppositeFacing(facing):
    return facing ^ 1


def cycleIndex(timer, count):
    return (timer // CYCLE_INTERVAL) % count


def _rotX(vec, degrees):
    t = math.radians(degrees)
    c, s = math.cos(t), math.sin(t)
    return (vec[0], vec[1] * c - vec[2] * s, vec[2] * c + vec[1] * s)


def _rotY(vec, degrees):
    t = math.radians(degrees)
    c, s = math.cos(t), math.sin(t)
    return (vec[0] * c + vec[2] * s, vec[1], vec[2] * c - vec[0] * s)


def lineCenter(facing, line):
    v = line * LINE_HEIGHT - LINES * LINE_HEIGHT / 2.0 + GLYPH_CENTER
    local = (SCREEN_OFFSET[0], SCREEN_OFFSET[1] - v * TEXT_SCALE, SCREEN_OFFSET[2])
    local = _rotX(local, TILT)
    point = tuple(SCREEN_ORIGIN[i] + local[i] - 0.5 for i in range(3))
    rotated = _rotY(point, _HORIZONTAL_ANGLE[facing])
    return tuple(round(rotated[i] + 0.5, 6) for i in range(3))


def boardRotation(facing):
    h, t = math.radians(_HORIZONTAL_ANGLE[facing]), math.radians(TILT)
    ch, sh, ct, st = math.cos(h), math.sin(h), math.cos(t), math.sin(t)
    beta = math.asin(max(-1.0, min(1.0, sh * ct)))
    a = math.atan2(st, ch * ct)
    c = math.atan2(-sh * st, ch)
    return tuple(round(value, 6) + 0.0 for value in (math.degrees(a), -math.degrees(beta), math.degrees(c)))


def boardScale():
    return TEXT_SCALE * PIXELS_PER_BOARD_SCALE
