# -*- coding: utf-8 -*-

BLOCK = "create_connected:sequenced_pulse_generator"
COMPONENT = "CreateConnectedSequencedPulseGeneratorComponent"

FACING_STATE = "create:facing"
SIGNAL_STATE = "create_connected:signal"
POWERED_STATE = "create_connected:powered"
RESET_STATE = "create_connected:reset"
HORIZONTAL_FACINGS = ("north", "east", "south", "west")

CAPACITY = 7
MAX_DEPTH = 10
ENDLESS_LOOPS = 101
SMOKE_CHANCE = 0.2
MAX_SIGNAL = 15

OUTPUT = "output"
TRANSFORM = "transform"
WAIT_FOR = "wait_for"
WAIT_FOR_MIN = "wait_for_min"
WAIT_FOR_MAX = "wait_for_max"
WAIT_FOR_EXACT = "wait_for_exact"
LOOP_FOR = "loop_for"
LOOP_IF = "loop_if"
LOOP_IF_MIN = "loop_if_min"
LOOP_IF_MAX = "loop_if_max"
LOOP_IF_EXACT = "loop_if_exact"
LOOP = "loop"
END = "end"


class Kind(object):

    def __init__(self, kindId, background, param, hasSignal, terminal, value=0, signal=0):
        self.id = kindId
        self.background = background
        self.param = param
        self.hasSignal = hasSignal
        self.terminal = terminal
        self.value = value
        self.signal = signal


KINDS = (
    Kind(OUTPUT, "instruction", (1, 600, 20), True, False, 10, 15),
    Kind(TRANSFORM, "instruction", (0, 9, 1), True, False, 2, 15),
    Kind(WAIT_FOR, "instruction", (0, 1, 1), True, False, 1, 0),
    Kind(WAIT_FOR_MIN, "instruction", (0, 15, 5), True, False, 8, 0),
    Kind(WAIT_FOR_MAX, "instruction", (0, 15, 5), True, False, 7, 0),
    Kind(WAIT_FOR_EXACT, "instruction", (0, 15, 5), True, False, 7, 0),
    Kind(LOOP_FOR, "delay", (1, 100, 10), False, False, 3),
    Kind(LOOP_IF, "delay", (0, 1, 1), False, False, 1),
    Kind(LOOP_IF_MIN, "delay", (0, 15, 5), False, False, 8),
    Kind(LOOP_IF_MAX, "delay", (0, 15, 5), False, False, 7),
    Kind(LOOP_IF_EXACT, "delay", (0, 15, 5), False, False, 7),
    Kind(LOOP, "end", None, False, True),
    Kind(END, "end", None, False, True),
)
KIND_OF = {kind.id: kind for kind in KINDS}
WAITS = frozenset((WAIT_FOR, WAIT_FOR_MIN, WAIT_FOR_MAX, WAIT_FOR_EXACT))
LOOP_IFS = frozenset((LOOP_IF, LOOP_IF_MIN, LOOP_IF_MAX, LOOP_IF_EXACT))
_TEXT = (type(""), type(u""))


def defaultRow(kindId):
    kind = KIND_OF[kindId]
    return (kind.id, kind.value, kind.signal)


def defaultProgram():
    return [defaultRow(OUTPUT), defaultRow(END)]


def _int(value):
    if isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _clamp(value, low, high):
    return low if value < low else high if value > high else value


def _rowParts(row):
    if isinstance(row, dict):
        return row.get("id"), row.get("value"), row.get("signal")
    if isinstance(row, (list, tuple)) and len(row) == 3:
        return row[0], row[1], row[2]
    return None, None, None


def normalize(rows):
    out = []
    if isinstance(rows, (list, tuple)):
        for row in rows[:CAPACITY]:
            kindId, value, signal = _rowParts(row)
            kind = KIND_OF.get(kindId) if isinstance(kindId, _TEXT) else None
            if kind is None:
                continue
            value, signal = _int(value), _int(signal)
            if kind.param is None:
                value = 0
            else:
                value = _clamp(kind.value if value is None else value, kind.param[0], kind.param[1])
            signal = _clamp(signal or 0, 0, MAX_SIGNAL) if kind.hasSignal else 0
            out.append((kind.id, value, signal))
            if kind.terminal:
                break
    return out or defaultProgram()


def serializeProgram(program):
    return ";".join("%s:%d:%d" % row for row in program)


def parseProgram(text):
    rows = []
    if isinstance(text, _TEXT) and text:
        for part in text.split(";"):
            fields = part.split(":")
            if len(fields) == 3:
                rows.append((str(fields[0]), fields[1], fields[2]))
    return normalize(rows)


def freshRows(program):
    return [-1 if row[0] == TRANSFORM else 0 for row in program]


class Machine(object):

    def __init__(self, program=None):
        self.program = list(program or defaultProgram())
        self.rows = freshRows(self.program)
        self.current = -1
        self.signal = 0
        self.previousInput = 0
        self.currentInput = 0
        self.loopCounter = 0
        self.lastBack = 0
        self.lastSide = False
        self.notified = False
        self.reconfigured = False
        self.output = 0
        self.published = 0
        self.extOut = False
        self.holdLeft = 0
        self.lowLeft = 0
        self.stretching = False
        self.level = 0
        self.overloaded = False
        self.endless = False
        self._tickStart = 0
        self._tickPeak = 0

    def idle(self):
        return self.current < 0

    def setProgram(self, program):
        self.program = list(program)
        reset(self)
        self.reconfigured = True


def _emit(machine, signal):
    machine.signal = signal
    if signal > machine._tickPeak:
        machine._tickPeak = signal


def transformValue(operation, value, constant):
    if operation == 0:
        result = value + constant
    elif operation == 1:
        result = value - constant
    elif operation == 2:
        result = constant - value
    elif operation == 3:
        result = value * constant
    elif operation == 4:
        result = 0 if constant == 0 else value // constant
    elif operation == 5:
        result = value & constant
    elif operation == 6:
        result = value | constant
    elif operation == 7:
        result = value ^ constant
    elif operation == 8:
        result = (value << constant) & 15
    elif operation == 9:
        result = (value >> constant) & 15
    else:
        result = constant
    return _clamp(result, 0, MAX_SIGNAL)


def _waitDone(kindId, target, previous, current):
    if kindId == WAIT_FOR:
        if target == 1:
            return previous == 0 and current > 0
        return previous > 0 and current == 0
    if kindId == WAIT_FOR_MIN:
        return previous < target <= current
    if kindId == WAIT_FOR_MAX:
        return previous > target >= current
    return previous != target and current == target


def _loopHolds(kindId, target, current):
    if kindId == LOOP_IF:
        return (current > 0) == (target == 1)
    if kindId == LOOP_IF_MIN:
        return current >= target
    if kindId == LOOP_IF_MAX:
        return current <= target
    return current == target


def _run(machine, index):
    kindId, value, _signal = machine.program[index]
    current = machine.currentInput
    if kindId == OUTPUT:
        machine.rows[index] += 1
        if machine.rows[index] >= value:
            machine.rows[index] = 0
            return index + 1, value <= 0
        return index, False
    if kindId == TRANSFORM:
        captured = machine.rows[index]
        if captured == -1:
            machine.rows[index] = current
        elif current != captured:
            machine.rows[index] = -1
            return index + 1, True
        return index, False
    if kindId in WAITS:
        return (index + 1, True) if _waitDone(kindId, value, machine.previousInput, current) else (index, False)
    if kindId == LOOP_FOR:
        machine.rows[index] += 1
        if machine.rows[index] >= value:
            machine.rows[index] = 0
            return index + 1, True
        return 0, True
    if kindId in LOOP_IFS:
        return (0, True) if _loopHolds(kindId, value, current) else (index + 1, True)
    if kindId == LOOP:
        return 0, True
    return -1, False


def _rowSignal(machine, index):
    kindId, value, signal = machine.program[index]
    if kindId == TRANSFORM:
        return transformValue(value, machine.currentInput, signal)
    return signal


def _execute(machine):
    depth = 0
    while True:
        index = machine.current
        if not 0 <= index < len(machine.program):
            dropped = machine.signal != 0
            machine.current = -1
            _emit(machine, 0)
            return dropped
        nextIndex, immediate = _run(machine, index)
        _emit(machine, _rowSignal(machine, index))
        machine.current = nextIndex
        if not immediate:
            machine.loopCounter = 0
            return False
        if depth >= MAX_DEPTH:
            machine.loopCounter += 1
            machine.overloaded = True
            if machine.loopCounter > ENDLESS_LOOPS:
                machine.loopCounter = 0
                machine.endless = True
            return False
        depth += 1


def reset(machine):
    machine.rows = freshRows(machine.program)
    machine.current = -1
    machine.loopCounter = 0
    _emit(machine, 0)


def _redstoneUpdate(machine, value):
    machine.currentInput = value
    if value == machine.previousInput or not machine.idle():
        return
    if value == 0:
        machine.previousInput = value
        return
    machine.current = 0
    machine.rows = freshRows(machine.program)
    _execute(machine)
    machine.previousInput = machine.currentInput


def neighborChanged(machine, back, side):
    previousSide = machine.lastSide
    machine.lastBack, machine.lastSide = back, side
    if side:
        if not previousSide:
            reset(machine)
        return
    _redstoneUpdate(machine, back)


def _recheck(machine):
    if machine.lastBack and not machine.lastSide:
        _redstoneUpdate(machine, machine.lastBack)


def blockEntityTick(machine):
    if machine.idle():
        return
    if _execute(machine):
        _recheck(machine)
    machine.previousInput = machine.currentInput


def step(machine, back, side):
    machine._tickStart = machine._tickPeak = machine.signal
    machine.overloaded = machine.endless = False
    if machine.reconfigured:
        _recheck(machine)
    if back != machine.lastBack or side != machine.lastSide:
        neighborChanged(machine, back, side)
    elif machine.notified:
        _recheck(machine)
    machine.reconfigured = machine.notified = False
    blockEntityTick(machine)
    if machine._tickStart == 0 and machine.signal == 0:
        machine.output = machine._tickPeak
    else:
        machine.output = machine.signal
    return machine.output


def align(machine, back, side):
    machine.lastBack, machine.lastSide = back, side


def resting(machine):
    return machine.idle() and not machine.extOut and machine.holdLeft == 0 and machine.lowLeft == 0 \
        and not machine.stretching and machine.output == 0


RUNTIME_FIELDS = ("current", "signal", "previousInput", "currentInput", "loopCounter", "output",
                  "extOut", "holdLeft", "lowLeft", "stretching", "level")
_BOOL_FIELDS = frozenset(("extOut", "stretching"))


def packRuntime(machine):
    head = ",".join(str(int(getattr(machine, name))) for name in RUNTIME_FIELDS)
    return head + "|" + ",".join(str(int(value)) for value in machine.rows)


def unpackRuntime(machine, text):
    if not isinstance(text, _TEXT) or "|" not in text:
        return False
    head, rows = text.split("|", 1)
    values = [_int(part) for part in head.split(",")]
    rowValues = [_int(part) for part in rows.split(",")] if rows else []
    if len(values) != len(RUNTIME_FIELDS) or None in values or len(rowValues) != len(machine.program) or None in rowValues:
        return False
    state = dict(zip(RUNTIME_FIELDS, values))
    if not -1 <= state["current"] <= len(machine.program):
        return False
    for name in ("signal", "previousInput", "currentInput", "output", "level"):
        state[name] = _clamp(state[name], 0, MAX_SIGNAL)
    for name in ("loopCounter", "holdLeft", "lowLeft"):
        state[name] = max(0, state[name])
    for name in RUNTIME_FIELDS:
        setattr(machine, name, bool(state[name]) if name in _BOOL_FIELDS else state[name])
    machine.rows = [_clamp(value, -1, 1 << 20) for value in rowValues]
    return True


TYPE_SHIFT_STEP = 5
SIGNAL_SHIFT_STEP = 5
KIND_INDEX = {kind.id: index for index, kind in enumerate(KINDS)}
TRANSFORM_FORMULAS = (u"I+C", u"I-C", u"C-I", u"I×C", u"I÷C", u"I&C", u"I|C", u"I^C", u"I<<C", u"I>>C")


def scrollState(state, low, high, forward, shift, shiftStep, step):
    state += step if forward else -step
    if shift:
        remainder = abs(state) % shiftStep
        state -= remainder if state >= 0 else -remainder
    return max(low, min(high - 1, state))


def _timeStep(value, forward, shift):
    if not forward:
        value -= 1
    if value < 20:
        return 20 if shift else 1
    return 100 if shift else 20


def scrollType(kindId, up, shift):
    step = TYPE_SHIFT_STEP if shift else 1
    return KINDS[scrollState(KIND_INDEX[kindId], 0, len(KINDS), not up, shift, TYPE_SHIFT_STEP, step)].id


def scrollValue(row, up, shift):
    kindId, value = row[0], row[1]
    kind = KIND_OF[kindId]
    if kind.param is None:
        return value
    low, high, shiftStep = kind.param
    step = _timeStep(value, up, shift) if kindId == OUTPUT else (shiftStep if shift else 1)
    return scrollState(value, low, high + 1, up, shift, shiftStep, step)


def scrollSignal(signal, up, shift):
    step = SIGNAL_SHIFT_STEP if shift else 1
    return scrollState(signal, 0, MAX_SIGNAL + 1, up, shift, SIGNAL_SHIFT_STEP, step)


def typedValue(row, text, fallback):
    kind = KIND_OF[row[0]]
    text = (text or u"").strip() if isinstance(text, _TEXT) else u""
    if kind.param is None or not text.isdigit() or len(text) > 6:
        return fallback
    value = int(text)
    if kind.id == OUTPUT and value >= 20:
        value = (value + 10) // 20 * 20
    return _clamp(value, kind.param[0], kind.param[1])


def typedSignal(text, fallback):
    text = (text or u"").strip() if isinstance(text, _TEXT) else u""
    if not text.isdigit() or len(text) > 6:
        return fallback
    return _clamp(int(text), 0, MAX_SIGNAL)


def setType(program, index, kindId):
    rows = list(program)
    if not 0 <= index < len(rows) or kindId not in KIND_OF:
        return rows
    rows[index] = defaultRow(kindId)
    if KIND_OF[kindId].terminal:
        del rows[index + 1:]
    elif index + 1 < CAPACITY and index + 1 == len(rows):
        rows.append(defaultRow(END))
    return rows


def setValue(program, index, value):
    rows = list(program)
    kindId, _value, signal = rows[index]
    rows[index] = (kindId, value, signal)
    return rows


def setSignal(program, index, signal):
    rows = list(program)
    kindId, value, _signal = rows[index]
    rows[index] = (kindId, value, signal)
    return rows


TEXTS = {
    "title": u"可编程脉冲生成器",
    "instruction": u"指令",
    "param": u"参数",
    "signal": u"信号强度",
    "on": u"开",
    "off": u"关",
    "instruction.output": u"输出",
    "instruction.output.descriptive": u"输出指定时长",
    "instruction.output.param": u"持续时间",
    "instruction.transform": u"变换直到改变",
    "instruction.transform.descriptive": u"变换输入直到信号改变",
    "instruction.transform.param": u"公式（I=输入，C=常量）",
    "instruction.transform.signal": u"常量（C）",
    "instruction.wait_for": u"等待",
    "instruction.wait_for.descriptive": u"等待输入改变",
    "instruction.wait_for.param": u"目标状态",
    "instruction.wait_for_min": u"输出直到信号最小为",
    "instruction.wait_for_min.descriptive": u"直到信号强度不小于设定值前输出",
    "instruction.wait_for_min.param": u"最小信号强度",
    "instruction.wait_for_max": u"输出直到信号最大为",
    "instruction.wait_for_max.descriptive": u"直到信号强度不大于设定值前输出",
    "instruction.wait_for_max.param": u"最大信号强度",
    "instruction.wait_for_exact": u"输出直到信号等于",
    "instruction.wait_for_exact.descriptive": u"直到信号强度等于设定值前输出",
    "instruction.wait_for_exact.param": u"目标信号强度",
    "instruction.loop_for": u"循环",
    "instruction.loop_for.descriptive": u"重复序列 X 次",
    "instruction.loop_for.param": u"循环次数",
    "instruction.loop_if": u"循环条件",
    "instruction.loop_if.descriptive": u"如果输入为指定信号则重复序列",
    "instruction.loop_if.param": u"目标状态",
    "instruction.loop_if_min": u"循环当信号最小为",
    "instruction.loop_if_min.descriptive": u"如果信号强度不小于设定值则循环",
    "instruction.loop_if_min.param": u"最小信号强度",
    "instruction.loop_if_max": u"循环当信号最大为",
    "instruction.loop_if_max.descriptive": u"如果信号强度不大于设定值则循环",
    "instruction.loop_if_max.param": u"最大信号强度",
    "instruction.loop_if_exact": u"循环当信号等于",
    "instruction.loop_if_exact.descriptive": u"如果信号强度等于设定值则循环",
    "instruction.loop_if_exact.param": u"目标信号强度",
    "instruction.loop": u"循环",
    "instruction.loop.descriptive": u"永远循环",
    "instruction.end": u"结束",
    "instruction.end.descriptive": u"结束",
}


def kindLabel(kindId):
    return TEXTS["instruction." + kindId]


def kindOption(kindId):
    return TEXTS["instruction.%s.descriptive" % kindId]


def paramTitle(kindId):
    return TEXTS.get("instruction.%s.param" % kindId, TEXTS["param"])


def signalTitle(kindId):
    return TEXTS.get("instruction.%s.signal" % kindId, TEXTS["signal"])


def formatValue(row):
    kindId, value = row[0], row[1]
    if kindId == OUTPUT:
        return u"%ds" % (value // 20) if value >= 20 else u"%dt" % value
    if kindId == TRANSFORM and 0 <= value < len(TRANSFORM_FORMULAS):
        return TRANSFORM_FORMULAS[value]
    if kindId in (WAIT_FOR, LOOP_IF):
        return TEXTS["on"] if value == 1 else TEXTS["off"]
    return u"%d" % value


_OPPOSITE = {"north": "south", "south": "north", "east": "west", "west": "east"}
_AXIS_OF_FACING = {"north": "z", "south": "z", "east": "x", "west": "x"}


def transformStates(states, transform):
    out = dict(states)
    facing = states.get(FACING_STATE)
    if facing not in HORIZONTAL_FACINGS:
        return out
    if transform.axis == "y":
        out[FACING_STATE] = transform.apply(facing)
    elif transform.turns == 2 and _AXIS_OF_FACING[facing] != transform.axis:
        out[FACING_STATE] = _OPPOSITE[facing]
    return out
