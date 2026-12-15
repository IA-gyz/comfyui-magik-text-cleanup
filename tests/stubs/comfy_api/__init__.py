"""Minimal stub of ComfyUI's comfy_api package.

Lets tests/test_text_cleanup.py import the node (magik_text_cleanup.py) and run
outside a ComfyUI checkout. Only the surface magik_text_cleanup.py and
__init__.py actually use is provided. When the real comfy_api is importable
(inside ComfyUI or the dev environment) the test module prefers it and never
looks at this stub.
"""