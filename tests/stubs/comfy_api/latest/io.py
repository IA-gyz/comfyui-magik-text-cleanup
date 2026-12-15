"""Minimal stub of comfy_api.latest.io: just enough for magik_text_cleanup.py's tests.

Mirrors the real API surface verified against ComfyUI's comfy_api/latest/_io.py:
Input.id/.default/.optional, Output.id/.display_name, Schema dataclass fields,
NodeOutput.result, and ComfyNode as a base class.
"""


class NodeOutput:
    def __init__(self, *args, ui=None, expand=None, block_execution=None):
        self.args = args
        self.ui = ui
        self.expand = expand
        self.block_execution = block_execution

    @property
    def result(self):
        return self.args if len(self.args) > 0 else None

    def __getitem__(self, index):
        return self.args[index]


class _Input:
    def __init__(self, id, display_name=None, optional=False, tooltip=None, **kwargs):
        self.id = id
        self.display_name = display_name
        self.optional = optional
        self.tooltip = tooltip
        for key, value in kwargs.items():
            setattr(self, key, value)


class _Output:
    def __init__(self, id=None, display_name=None, tooltip=None, is_output_list=False):
        self.id = id
        self.display_name = display_name if display_name else id
        self.tooltip = tooltip
        self.is_output_list = is_output_list


class _Type:
    @staticmethod
    def Input(id, **kwargs):
        return _Input(id, **kwargs)

    @staticmethod
    def Output(id=None, **kwargs):
        return _Output(id, **kwargs)


class String(_Type):
    pass


class Combo(_Type):
    pass


class Boolean(_Type):
    pass


class Int(_Type):
    pass


class Schema:
    def __init__(self, *, node_id, display_name=None, category="sd",
                 inputs=None, outputs=None, **kwargs):
        self.node_id = node_id
        self.display_name = display_name
        self.category = category
        self.inputs = list(inputs or [])
        self.outputs = list(outputs or [])
        for key, value in kwargs.items():
            setattr(self, key, value)


class ComfyNode:
    @classmethod
    def GET_SCHEMA(cls):
        return cls.define_schema()