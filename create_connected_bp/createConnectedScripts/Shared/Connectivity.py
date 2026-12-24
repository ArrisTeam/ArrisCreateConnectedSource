# -*- coding: utf-8 -*-

AXES = ("x", "y", "z")
_NEGATIVE = ((-1, 0, 0), (0, -1, 0), (0, 0, -1))


def offset(pos, delta):
    return (pos[0] + delta[0], pos[1] + delta[1], pos[2] + delta[2])


def at(origin, axis, length, first, second):
    if axis == "x":
        return (origin[0] + length, origin[1] + first, origin[2] + second)
    if axis == "y":
        return (origin[0] + first, origin[1] + length, origin[2] + second)
    return (origin[0] + first, origin[1] + second, origin[2] + length)


def cellsOf(controller, axis, width, length):
    return [at(controller, axis, layer, first, second) for layer in range(length) for first in range(width)
            for second in range(width)]


def contains(controller, axis, width, length, pos):
    return all(0 <= pos[i] - controller[i] < (length if AXES[i] == axis else width) for i in range(3))


def _largestFirst(entries):
    heap, out = [], []
    for entry in entries:
        index = len(heap)
        heap.append(entry)
        while index and entry[0] > heap[(index - 1) // 2][0]:
            heap[index] = heap[(index - 1) // 2]
            index = (index - 1) // 2
        heap[index] = entry
    while heap:
        out.append(heap[0][1])
        last, index = heap.pop(), 0
        while 2 * index + 1 < len(heap):
            child = 2 * index + 1
            if child + 1 < len(heap) and heap[child + 1][0] > heap[child][0]:
                child += 1
            if last[0] >= heap[child][0]:
                break
            heap[index] = heap[child]
            index = child
        if heap:
            heap[index] = last
    return out


class Part(object):

    def __init__(self, controller=None, width=1, height=1, axis="y"):
        self.controller = controller
        self.width = width
        self.height = height
        self.axis = axis


class Structure(object):

    def __init__(self, world, maxWidth, maxLength, perBlock=0, inherit=None):
        self.world = world
        self.maxWidth = maxWidth
        self.maxLength = maxLength
        self.perBlock = perBlock
        self._inherit = inherit
        self._controllers = {}
        self._loose = set()


    def _part(self, pos):
        return self.world.part(pos)

    def _isController(self, pos, part):
        return part.controller is None or part.controller == pos

    def _controllerOf(self, pos):
        if pos not in self._controllers:
            part = self._part(pos)
            controllerPos = None
            if part is not None:
                controllerPos = pos if self._isController(pos, part) else part.controller
                if controllerPos != pos and self._part(controllerPos) is None:
                    controllerPos = None
            self._controllers[pos] = controllerPos
        controllerPos = self._controllers[pos]
        if controllerPos is None:
            return None
        controller = self._part(controllerPos)
        return (controllerPos, controller) if controller is not None else None

    def _fluid(self, pos):
        if not self.perBlock:
            return None
        fluid = self.world.fluid(pos)
        return fluid if fluid and fluid[0] is not None and (fluid[1] > 0 or self.world.creative(pos)) else None


    def update(self, start):
        part = self._part(start)
        return self.formMulti(start) if part is not None and self._isController(start, part) else []

    def formMulti(self, start):
        self._controllers, self._loose = {}, set()
        for pos in _largestFirst(self._candidates(start)):
            self._tryToForm(pos, False)
        return sorted(self._loose)

    def canGrow(self, start):
        self._controllers = {}
        for amount, pos in self._candidates(start):
            part = self._part(pos)
            if amount > part.width * part.width * part.height:
                return True
        return False

    def _candidates(self, start):
        first = self._part(start)
        if first is None:
            return []
        axis = first.axis
        bounds = [None, None, None]
        if axis == "y":
            bounds[0], bounds[2] = start[0] - self.maxWidth, start[2] - self.maxWidth
        else:
            bounds[1] = start[1] - self.maxWidth
        frontier, visited, queue = [start], set(), []
        while frontier:
            pos = frontier.pop(0)
            if pos in visited:
                continue
            visited.add(pos)
            amount = self._tryToForm(pos, True)
            if amount > 1:
                queue.append((amount, pos))
            for delta in _NEGATIVE:
                nextPos = offset(pos, delta)
                if any(bound is not None and nextPos[i] <= bound for i, bound in enumerate(bounds)):
                    continue
                if nextPos not in visited and self._part(nextPos) is not None:
                    frontier.append(nextPos)
        return queue

    def _tryToForm(self, pos, simulate):
        part = self._part(pos)
        if part is None or not self._isController(pos, part):
            return 0
        bestWidth, bestAmount = 1, -1
        for width in range(1, self.maxWidth + 1):
            amount = self._tryOfWidth(pos, part.axis, width, True)
            if amount < bestAmount:
                continue
            bestWidth, bestAmount = width, amount
        if not simulate:
            if part.width == bestWidth and bestWidth * bestWidth * part.height == bestAmount:
                return bestAmount
            self.split(pos)
            self._tryOfWidth(pos, part.axis, bestWidth, False)
            self._write(pos, Part(None, bestWidth, bestAmount // (bestWidth * bestWidth), part.axis))
            self._loose.discard(pos)
        return bestAmount

    def _contained(self, axis, origin, width, controllerPos, controllerWidth):
        crossAxes = {"x": (1, 2), "y": (0, 2), "z": (0, 1)}[axis]
        for i in crossAxes:
            if controllerPos[i] < origin[i] or controllerPos[i] + controllerWidth > origin[i] + width:
                return False
        return True

    def _tryOfWidth(self, origin, axis, width, simulate):
        amount, height = 0, 0
        originFluid = self._fluid(origin)
        for layer in range(self.maxLength(axis, width)):
            if not self._layerFits(origin, axis, width, layer, originFluid):
                break
            amount += width * width
            height += 1
        if simulate:
            return amount
        for cell in cellsOf(origin, axis, width, height):
            if cell == origin or self._part(cell) is None:
                continue
            self._mergeFluid(origin, cell, originFluid is None)
            if self.split(cell):
                self._mergeFluid(origin, cell, False)
            self._write(cell, Part(origin, width, height, axis))
            self._controllers[cell] = origin
            self._loose.discard(cell)
        return amount

    def _layerFits(self, origin, axis, width, layer, originFluid):
        for first in range(width):
            for second in range(width):
                found = self._controllerOf(at(origin, axis, layer, first, second))
                if found is None:
                    return False
                controllerPos, controller = found
                if controller.width > width:
                    return False
                if controller.width == width and controller.height == self.maxLength(axis, width):
                    return False
                if controller.axis != axis:
                    return False
                if controllerPos != origin and not self._contained(axis, origin, width, controllerPos, controller.width):
                    return False
                if originFluid is not None:
                    other = self._fluid(controllerPos)
                    if other is not None and other[0] != originFluid[0]:
                        return False
        return True

    def _mergeFluid(self, origin, cell, originWasEmpty):
        if not self.perBlock:
            return
        fluid = self._fluid(cell)
        if fluid is None:
            return
        target = self._fluid(origin)
        if self.world.creative(origin):
            if originWasEmpty:
                self.world.setFluid(origin, fluid[0], fluid[1])
            return
        if target is None:
            self.world.setFluid(origin, fluid[0], fluid[1])
        elif target[0] == fluid[0]:
            self.world.setFluid(origin, target[0], target[1] + fluid[1])
        self.world.setFluid(cell, None, 0)

    def split(self, pos, removed=False):
        part = self._part(pos)
        found = self._controllerOf(pos) if part is not None else None
        if found is None and (part is None or part.controller is None):
            return []
        controllerPos, controller = found or (part.controller, part)
        if controller.width == 1 and controller.height == 1:
            return []
        fluid = self._fluid(controllerPos)
        left = 0
        creative = bool(self.perBlock) and self.world.creative(controllerPos)
        gone = removed and controllerPos == pos
        if fluid is not None and not creative:
            left = fluid[1] if gone else max(0, fluid[1] - self.perBlock)
            if not gone:
                self.world.setFluid(controllerPos, fluid[0], fluid[1] - left)
        out = []
        for cell in cellsOf(controllerPos, controller.axis, controller.width, controller.height):
            part = self._part(cell) if not (removed and cell == pos) else None
            if part is None:
                continue
            owner = cell if self._isController(cell, part) else part.controller
            if owner != controllerPos:
                continue
            if self._inherit is not None and found is not None:
                self._inherit(cell, None if gone else controllerPos)
            self._write(cell, Part(None, 1, 1, part.axis))
            self._controllers[cell] = cell
            out.append(cell)
            if fluid is None or cell == controllerPos:
                continue
            if creative:
                if self._fluid(cell) is None:
                    self.world.setFluid(cell, fluid[0], fluid[1])
            elif left > 0:
                share = min(self.perBlock, left)
                self._add(cell, fluid[0], share)
                left -= share
        if removed:
            left -= min(left, self.perBlock)
        if left > 0 and out:
            self._add(out[-1], fluid[0], left)
        self._loose.update(out)
        return out

    def _add(self, cell, kind, amount):
        held = self._fluid(cell)
        self.world.setFluid(cell, kind, amount + (held[1] if held is not None and held[0] == kind else 0))

    def _write(self, pos, part):
        self.world.setPart(pos, part)
        self.world.changed(pos)
