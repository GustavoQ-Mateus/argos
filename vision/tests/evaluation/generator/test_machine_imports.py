import subprocess
import sys

PROGRAM = """
import sys
import types

ON_THE_MACHINE = {"argos", "numpy", "carla"}


class OnlyWhatTheMachineHas:
    def find_spec(self, name, path=None, target=None):
        top = name.partition(".")[0]
        if top in sys.stdlib_module_names or top in ON_THE_MACHINE or top.startswith("_"):
            return None
        raise ImportError(f"{name} is not installed on the machine")


carla = types.ModuleType("carla")
carla.__getattr__ = lambda name: type(name, (), {})
sys.modules["carla"] = carla
sys.meta_path.insert(0, OnlyWhatTheMachineHas())

import argos.evaluation.adapters.carla_scenario
import argos.evaluation.adapters.ffmpeg_sink
import argos.evaluation.generator.run
"""


def test_the_generator_imports_only_what_the_machine_installs() -> None:
    completed = subprocess.run(
        [sys.executable, "-c", PROGRAM], capture_output=True, text=True, timeout=120, check=False
    )

    assert completed.returncode == 0, completed.stderr
