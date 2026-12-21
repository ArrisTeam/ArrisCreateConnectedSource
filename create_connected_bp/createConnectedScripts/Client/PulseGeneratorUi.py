# -*- coding: utf-8 -*-

import time

from ..QuModLibs.Client import AllowCall, Call, clientApi, levelId
from ..QuModLibs.UI import ScreenNodeWrapper
from ..Shared import PulseGenerator as Model

ViewBinder = clientApi.GetViewBinderCls()
compFactory = clientApi.GetEngineCompFactory()

SCREEN_DEF = "create_connected_spg.screen"
ROOT_PATH = "/variables_button_mappings_and_controls/safezone_screen_matrix/inner_matrix/safezone_screen_panel/root_screen_panel"
MAIN = ROOT_PATH + "/main"
ROW_PATH = MAIN + "/row%d/%s"
HOVER_TEXT = "/button/hover/hover_text"
BLOCK_ICON = MAIN + "/block_icon"
DETAILS = MAIN + "/details"
DETAILS_LABEL = DETAILS + "/panel_image/text_label"
PREFIX = "#spg_"
CONFIGURE_API = "CreateConnectedConfigurePulseGenerator"

ROWS = Model.CAPACITY
INPUTS = ("type", "value", "signal")
EDITABLE = ("value", "signal")
BACKGROUNDS = ("instruction", "delay", "end")
REVALIDATE_TICKS = 20
SCROLL_SOUND = "note.hat"
SCROLL_VOLUME = 0.25
SOUND_GAP = 0.05
DRAG_UNITS_PER_STEP = 3.0
TOUCH_UP, TOUCH_DOWN, TOUCH_CANCEL, TOUCH_MOVE = 0, 1, 3, 4
KEY_SHIFT = str(clientApi.GetMinecraftEnum().KeyBoardType.KEY_LSHIFT)
TICKS_SUFFIX = u"（刻）"


def _str(text):
    if bytes is str and not isinstance(text, bytes):
        return (text or u"").encode("utf-8")
    if bytes is not str and isinstance(text, bytes):
        return text.decode("utf-8", "replace")
    return text or ""


def _uiText(text):
    return _str(text).replace("%", "%%")


def rowPath(row, name):
    return ROW_PATH % (row, name)


def _sdk():
    from ..CreateSDK import ClientScreens
    return ClientScreens


@ScreenNodeWrapper.autoRegister(SCREEN_DEF)
class PulseGeneratorUi(ScreenNodeWrapper):
    def __init__(self, namespace, name, param):
        ScreenNodeWrapper.__init__(self, namespace, name, param)
        param = param or {}
        self.blockPos = [int(v) for v in (param.get("pos") or ())]
        self.dimensionId = int(param.get("dimensionId") or 0)
        self._movingSubmit = param.get("movingSubmit")
        self._rows = Model.normalize(param.get("rows"))
        self._initial = list(self._rows)
        self._hover = None
        self._shiftHeld = False
        self._lastSound = 0.0
        self._ticks = 0
        self._drag = {}
        self._editing = None
        self._editPushing = False
        from mod.client.system import clientSystem

        self.eventUtil = clientSystem.eventUtil


    def Create(self):
        ScreenNodeWrapper.Create(self)
        self.eventUtil.instance.ListenForEngineClient("OnSimTickClientEvent", self, self.Tick)
        self.eventUtil.instance.ListenForEngineClient("MouseWheelClientEvent", self, self.OnMouseWheel)
        self.eventUtil.instance.ListenForEngineClient("OnKeyPressInGame", self, self.OnKeyPress)
        self._show(DETAILS, False)
        self._setup()

    def _setup(self):
        control = self._control(BLOCK_ICON)
        if control:
            control.asItemRenderer().SetUiItem(Model.BLOCK, 0, False)
        self._syncView()
        for row in range(ROWS):
            for kind in INPUTS:
                self._bindHover(rowPath(row, kind), getattr(self, _hoverName(kind, row)))
            for field in EDITABLE:
                self._bindDrag(field, row)

    def Destroy(self):
        self.eventUtil.instance.UnListenForEngineClient("OnSimTickClientEvent", self, self.Tick)
        self.eventUtil.instance.UnListenForEngineClient("MouseWheelClientEvent", self, self.OnMouseWheel)
        self.eventUtil.instance.UnListenForEngineClient("OnKeyPressInGame", self, self.OnKeyPress)
        self._commitEdit()
        self._send()
        ScreenNodeWrapper.Destroy(self)

    def Tick(self, args):
        self._ticks += 1
        if self._ticks % REVALIDATE_TICKS == 0:
            self._revalidate()

    def _send(self):
        if self._rows == self._initial:
            return
        self._initial = list(self._rows)
        rows = [list(row) for row in self._rows]
        if self._movingSubmit:
            self._movingSubmit(rows)
        elif self.blockPos:
            Call(CONFIGURE_API, list(self.blockPos), self.dimensionId, rows)


    def _row(self, row):
        return self._rows[row] if 0 <= row < len(self._rows) else None

    def _has(self, field, instruction):
        if instruction is None:
            return False
        kind = Model.KIND_OF[instruction[0]]
        if field == "value":
            return kind.param is not None
        if field == "signal":
            return kind.hasSignal
        return True

    def _isEditing(self, field, row):
        return self._editing is not None and self._editing["field"] == field and self._editing["row"] == row

    def _desiredVisible(self):
        wanted = {}
        for row in range(ROWS):
            instruction = self._row(row)
            background = Model.KIND_OF[instruction[0]].background if instruction else None
            for name in BACKGROUNDS:
                wanted[rowPath(row, "bg_" + name)] = name == background
            for field in INPUTS:
                present = self._has(field, instruction)
                editing = self._isEditing(field, row)
                wanted[rowPath(row, field)] = present
                wanted[rowPath(row, field + "_label")] = present and not editing
                if field in EDITABLE:
                    wanted[rowPath(row, field + "_edit")] = present and editing
        return wanted

    def _syncView(self):
        for path, visible in self._desiredVisible().items():
            self._show(path, visible)
        for row in range(ROWS):
            self._paintRow(row)

    def _revalidate(self):
        for path, visible in self._desiredVisible().items():
            control = self._control(path)
            if control and control.GetVisible() != visible:
                self._setup()
                return

    def _paintRow(self, row):
        instruction = self._row(row)
        if instruction is None:
            return
        sdk = _sdk()
        kindId = instruction[0]
        options = [Model.kindOption(kind.id) for kind in Model.KINDS]
        self._setText(rowPath(row, "type_label"), Model.kindLabel(kindId))
        self._setTip(rowPath(row, "type"), sdk.selectionTooltip(Model.TEXTS["instruction"], options,
                                                                Model.KIND_INDEX[kindId]))
        if self._has("value", instruction):
            self._setText(rowPath(row, "value_label"), Model.formatValue(instruction))
            self._setTip(rowPath(row, "value"), sdk.scrollTooltip(Model.paramTitle(kindId)))
        if self._has("signal", instruction):
            self._setText(rowPath(row, "signal_label"), u"%d" % instruction[2])
            self._setTip(rowPath(row, "signal"), sdk.scrollTooltip(Model.signalTitle(kindId)))


    def _setType(self, row, kindId):
        instruction = self._row(row)
        if instruction is None or kindId == instruction[0]:
            return
        self._rows = Model.setType(self._rows, row, kindId)
        self._editing = None
        self._syncView()
        self._scrollSound(Model.KIND_INDEX[kindId], 0, len(Model.KINDS))
        self._details(Model.TEXTS["instruction"], Model.kindOption(kindId))

    def _setValue(self, row, value):
        instruction = self._row(row)
        if instruction is None or value == instruction[1]:
            return
        self._rows = Model.setValue(self._rows, row, value)
        instruction = self._rows[row]
        self._paintRow(row)
        low, high, _shiftStep = Model.KIND_OF[instruction[0]].param
        self._scrollSound(value, low, high + 1)
        self._details(Model.paramTitle(instruction[0]), Model.formatValue(instruction))

    def _setSignal(self, row, signal):
        instruction = self._row(row)
        if instruction is None or signal == instruction[2]:
            return
        self._rows = Model.setSignal(self._rows, row, signal)
        self._paintRow(row)
        self._scrollSound(signal, 0, Model.MAX_SIGNAL + 1)
        self._details(Model.signalTitle(instruction[0]), u"%d" % signal)

    def _scrollSound(self, state, low, high):
        now = time.time()
        if now - self._lastSound < SOUND_GAP:
            return
        self._lastSound = now
        compFactory.CreateCustomAudio(levelId).PlayCustomUIMusic(SCROLL_SOUND, SCROLL_VOLUME,
                                                                 _sdk().scrollPitch(state, low, high), False)

    def _scrolled(self, field, instruction, up, shift):
        if field == "value":
            return Model.scrollValue(instruction, up, shift)
        return Model.scrollSignal(instruction[2], up, shift)

    def _apply(self, field, row, value):
        if field == "value":
            self._setValue(row, value)
        else:
            self._setSignal(row, value)


    def _bindHover(self, path, callback):
        control = self._control(path + "/button")
        if control is None:
            return
        button = control.asButton()
        button.AddHoverEventParams()
        button.SetButtonHoverInCallback(callback)
        button.SetButtonHoverOutCallback(callback)

    def _onHover(self, key, args):
        if args.get("isHoverIn"):
            self._hover = key
        elif self._hover == key:
            self._hover = None

    def OnKeyPress(self, args):
        if str(args.get("key")) == KEY_SHIFT:
            self._shiftHeld = str(args.get("isDown")) == "1"

    def OnMouseWheel(self, args):
        if self._hover is None:
            return
        field, row = self._hover
        instruction = self._row(row)
        if not self._has(field, instruction):
            return
        up = bool(args.get("direction"))
        if field == "type":
            self._setType(row, Model.scrollType(instruction[0], up, self._shiftHeld))
        else:
            self._apply(field, row, self._scrolled(field, instruction, up, self._shiftHeld))


    def _clickType(self, row):
        instruction = self._row(row)
        if instruction is not None:
            index = (Model.KIND_INDEX[instruction[0]] + 1) % len(Model.KINDS)
            self._setType(row, Model.KINDS[index].id)

    @ViewBinder.binding(ViewBinder.BF_ButtonClickUp, PREFIX + "confirm")
    def OnConfirm(self, args):
        self.popScreen()


    def _bindDrag(self, field, row):
        control = self._control(rowPath(row, field) + "/button")
        button = control.asButton() if control else None
        if button is None:
            return
        control.SetTouchEnable(True)
        button.AddTouchEventParams({"isSwallow": True})

        def _handler(args, field=field, row=row):
            self._onTouch(field, row, args)

        button.SetButtonTouchDownCallback(_handler)
        button.SetButtonTouchMoveCallback(_handler)
        button.SetButtonTouchUpCallback(_handler)
        button.SetButtonTouchCancelCallback(_handler)

    def _onTouch(self, field, row, args):
        instruction = self._row(row)
        if not self._has(field, instruction):
            return
        event = args.get("TouchEvent")
        x = args.get("TouchPosX", 0.0)
        drag = self._drag
        if event == TOUCH_DOWN:
            base = instruction[1] if field == "value" else instruction[2]
            self._drag = {"field": field, "row": row, "x": x, "base": base, "steps": 0}
        elif drag.get("row") != row or drag.get("field") != field:
            return
        elif event == TOUCH_MOVE:
            steps = int((x - drag["x"]) / DRAG_UNITS_PER_STEP)
            if steps != drag["steps"]:
                drag["steps"] = steps
                value = drag["base"]
                for _ in range(abs(steps)):
                    if field == "value":
                        current = (instruction[0], value, instruction[2])
                    else:
                        current = (instruction[0], instruction[1], value)
                    value = self._scrolled(field, current, steps > 0, False)
                self._apply(field, row, value)
        elif event == TOUCH_UP:
            self._drag = {}
            if drag["steps"] == 0:
                self._beginEdit(field, row)
        elif event == TOUCH_CANCEL:
            self._drag = {}


    def _beginEdit(self, field, row):
        instruction = self._row(row)
        control = self._control(rowPath(row, field + "_edit"))
        if not self._has(field, instruction) or control is None:
            return
        self._commitEdit()
        current = instruction[1] if field == "value" else instruction[2]
        self._editing = {"field": field, "row": row, "initial": current}
        self._editPushing = True
        control.asTextEditBox().SetEditText("")
        self._editPushing = False
        self._syncView()
        self.SetSelectControl(rowPath(row, field + "_edit"), True)
        kindId = instruction[0]
        if field == "value":
            low, high, _shiftStep = Model.KIND_OF[kindId].param
            title = Model.paramTitle(kindId) + (TICKS_SUFFIX if kindId == Model.OUTPUT else u"")
        else:
            low, high, title = 0, Model.MAX_SIGNAL, Model.signalTitle(kindId)
        self._details(title, u"%d~%d，当前 %d" % (low, high, current), force=True)

    def _finishEdit(self, field, row, text):
        editing = self._editing
        if editing is None or editing["field"] != field or editing["row"] != row:
            return
        self._editing = None
        instruction = self._row(row)
        if self._has(field, instruction):
            text = _sdk().unfilterNumber(text)
            if field == "value":
                self._setValue(row, Model.typedValue(instruction, text, editing["initial"]))
            else:
                self._setSignal(row, Model.typedSignal(text, editing["initial"]))
        self._syncView()

    def _commitEdit(self):
        if self._editing is None:
            return
        field, row = self._editing["field"], self._editing["row"]
        control = self._control(rowPath(row, field + "_edit"))
        self._finishEdit(field, row, control.asTextEditBox().GetEditText() if control is not None else None)

    def _onEdit(self, field, row, args):
        if self._editPushing or not args.get("Finish"):
            return
        self._finishEdit(field, row, args.get("Text"))


    def _control(self, path):
        return self.GetBaseUIControl(path)

    def _show(self, path, visible):
        control = self._control(path)
        if control:
            control.SetVisible(bool(visible))

    def _setText(self, path, text):
        control = self._control(path)
        if control:
            control.asLabel().SetText(_str(text))

    def _setTip(self, path, text):
        control = self._control(path + HOVER_TEXT)
        if control:
            control.SetPropertyBag({"#hover_text": _uiText(text)})

    def _details(self, title, value, force=False):
        sdk = _sdk()
        if not force and sdk.getInputMode() != sdk.INPUT_MODE_TOUCH:
            return
        details = self._control(DETAILS)
        if details is None:
            return
        details.SetVisible(True)
        self._setText(DETAILS_LABEL, _uiText(title + u"：" + value))
        details.resetAnimation()


def _hoverName(field, row):
    return "On%s%dHover" % (field.capitalize(), row)


def _attach(name, method, binding=None):
    method.__name__ = name
    if binding is not None:
        method = ViewBinder.binding(binding[0], binding[1])(method)
    setattr(PulseGeneratorUi, name, method)


def _hoverMethod(field, row):
    def method(self, args):
        self._onHover((field, row), args)

    return method


def _typeClickMethod(row):
    def method(self, args):
        self._clickType(row)

    return method


def _noClickMethod():
    def method(self, args):
        pass

    return method


def _editMethod(field, row):
    def method(self, args):
        self._onEdit(field, row, args)

    return method


def _attachRow(row):
    for field in INPUTS:
        _attach(_hoverName(field, row), _hoverMethod(field, row))
    _attach("OnType%dClick" % row, _typeClickMethod(row), (ViewBinder.BF_ButtonClickUp, "%stype_%d" % (PREFIX, row)))
    for field in EDITABLE:
        name = field.capitalize()
        _attach("On%s%dClick" % (name, row), _noClickMethod(),
                (ViewBinder.BF_ButtonClickUp, "%s%s_%d" % (PREFIX, field, row)))
        _attach("On%s%dEdit" % (name, row), _editMethod(field, row),
                (ViewBinder.BF_EditChanged | ViewBinder.BF_EditFinished, "%s%s_edit_%d" % (PREFIX, field, row)))


for _row in range(ROWS):
    _attachRow(_row)


@AllowCall
def CreateConnectedOpenPulseGenerator(data):
    PulseGeneratorUi.pushScreen("", data or {})
