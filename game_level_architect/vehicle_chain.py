"""Draw a Vehicle: chains -- units hooked on one behind the other on their couplings (trains, road trains, caravans)."""


from mathutils import Matrix


# ------------------------------------------------------------------------------------- chains: trailers and trains

def _unit_parts(model):
    """The parts of one unit (not of the units hooked on behind it)."""
    out, todo = [], list(model.children)
    while todo:
        o = todo.pop()
        if o.get("gla_design_model") is not None:
            continue
        out.append(o)
        todo += list(o.children)
    return out


def _body_span(model):
    body = next((o for o in _unit_parts(model) if o.name.split(".")[0] == "Body"), None)
    ys = [v.co.y for v in body.data.vertices]
    return min(ys), max(ys)


def unit_couplings(model):
    """-> (front coupling part, rear coupling part), None where the unit has none."""
    lo, hi = _body_span(model)
    mid = (lo + hi) / 2
    parts = [o for o in _unit_parts(model) if o.name.startswith("Coupling_")]
    front = min((o for o in parts if o.location.y < mid), key=lambda o: o.location.y, default=None)
    rear = max((o for o in parts if o.location.y >= mid), key=lambda o: o.location.y, default=None)
    return front, rear


def attach_unit(context, previous, unit, gap=0.0):
    """Hook `unit` on behind `previous`: its front coupling sits on the rear coupling of the one before, and it swings around it."""
    _front_prev, rear = unit_couplings(previous)
    front, _rear = unit_couplings(unit)
    context.view_layer.update()
    if rear is None or front is None:                              # no couplings: butt the bodies together
        unit.parent = previous
        unit.matrix_parent_inverse = Matrix.Identity(4)
        unit.location = (0, _body_span(previous)[1] - _body_span(unit)[0] + gap, 0)
    else:
        unit.parent = rear
        unit.matrix_parent_inverse = Matrix.Identity(4)
        unit.location = (-front.location.x, -front.location.y + gap, 0)
        context.view_layer.update()
        top = previous
        while top.parent is not None:
            top = top.parent
        unit.location.z = top.matrix_world.translation.z - rear.matrix_world.translation.z
    previous["gla_chain_next"] = unit.name
    unit["gla_chain_previous"] = previous.name
    context.view_layer.update()


CHAIN_ITEMS = (('TRAIN', "Train", "A locomotive and rail cars"), ('ROADTRAIN', "Road train", "A truck cab and trailers"),
               ('CARAVAN', "Car and caravan", "A sedan pulling a caravan"))


_CHAINS = {'TRAIN': ('LOCO', 'RAILCAR'), 'ROADTRAIN': ('TRUCKCAB', 'TRAILER'), 'CARAVAN': ('SEDAN', 'CARAVAN')}


def _unit_model(obj):
    while obj is not None and obj.get("gla_design_model") is None:
        obj = obj.parent
    return obj
