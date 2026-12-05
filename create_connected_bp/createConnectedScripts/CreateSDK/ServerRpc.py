# -*- coding: utf-8 -*-
from ._binding import ModuleBinding, requireHost

requireHost(__name__)

_b0 = ModuleBinding('Content.Server.Helpers.RpcGuard')

rpcEndpoint = _b0.bind('rpcEndpoint')
positional = _b0.bind('positional')
