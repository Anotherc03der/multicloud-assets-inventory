"""Configuration discovery and loading."""

import json
import os


def load_config(path):
    path = os.fspath(path)
    with open(path, encoding="utf-8") as fh:
        if path.endswith((".yaml", ".yml")):
            import yaml
            return yaml.safe_load(fh)
        return json.load(fh)


def find_config(explicit=None):
    if explicit:
        return os.path.abspath(os.path.expanduser(explicit))
    env_path = os.environ.get("MCAI_CONFIG")
    if env_path:
        return os.path.abspath(os.path.expanduser(env_path))
    names = ("inventory_config.yaml", "inventory_config.yml", "inventory_config.json")
    module_dir = os.path.dirname(os.path.abspath(__file__))
    project_root = os.path.abspath(os.path.join(module_dir, "..", ".."))
    for base in (os.getcwd(), project_root, module_dir):
        for name in names:
            candidate = os.path.join(base, name)
            if os.path.exists(candidate):
                return candidate
    raise SystemExit("no config file found; copy config.example.yaml to inventory_config.yaml or pass --config")
