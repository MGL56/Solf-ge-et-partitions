"""``onnxruntime`` pour Android : même usage que le module Python, calculs en Java.

Il n'existe pas de module Python onnxruntime pour Android, mais sa version Java est publiée
par Microsoft. ``install`` met ici ce que ``solfege/vendor/homr`` en utilise, sans avoir à
le modifier. Voir ``OnnxSession.java``.
"""
from __future__ import annotations

import os
import sys
import types

import numpy as np

TYPES = {"FLOAT": np.float32, "DOUBLE": np.float64, "INT64": np.int64, "INT32": np.int32,
         "BOOL": np.bool_}
NAMES = {np.dtype(v): k for k, v in TYPES.items()}
THREADS = max(1, min(4, (os.cpu_count() or 2) // 2))  # les cœurs rapides du téléphone

_java_class = None


def _java():
    global _java_class
    if _java_class is None:
        from jnius import autoclass  # type: ignore

        _java_class = autoclass("org.solfege.pianonotes.OnnxSession")
    return _java_class


class Output:
    """Sortie du dernier calcul. Elle n'est copiée dans Python que si on la lit."""

    def __init__(self, session, name):
        self._session = session
        self.name = name

    def numpy(self):
        kind, _, shape = self._session.describe(self.name).partition(";")
        data = self._session.output(self.name)
        data = data.tostring() if hasattr(data, "tostring") else bytes(data)
        dims = [int(n) for n in shape.split(",")] if shape else []
        return np.frombuffer(data, dtype=TYPES[kind]).reshape(dims).copy()


class OrtValue:
    def __init__(self, array):
        self.array = array

    @staticmethod
    def ortvalue_from_numpy(array, _device="cpu", _device_id=0):
        return OrtValue(array)


class IoBinding:
    def __init__(self, session):
        self._session = session
        self._outputs: list[str] = []

    def bind_cpu_input(self, name, array):
        array = np.ascontiguousarray(array)
        self._session.input(name, array.tobytes(), ",".join(map(str, array.shape)),
                            NAMES[array.dtype])

    def bind_ortvalue_input(self, name, value):
        if isinstance(value, Output):
            self._session.reuse(name, value.name)
        else:
            self.bind_cpu_input(name, value.array)

    def bind_output(self, name, *_device):
        if name not in self._outputs:
            self._outputs.append(name)

    def run(self):
        self._session.run(",".join(self._outputs))

    def get_outputs(self):
        return [Output(self._session, name) for name in self._outputs]


class InferenceSession:
    def __init__(self, path, providers=None):
        self._session = _java()(path, THREADS)

    def __del__(self):  # Java ne rend pas de lui-même la mémoire d'un modèle
        session = getattr(self, "_session", None)
        if session is not None:
            session.close()

    def io_binding(self):
        return IoBinding(self._session)

    def run_with_iobinding(self, iobinding):
        iobinding.run()

    def run(self, outputs, inputs):
        binding = self.io_binding()
        for name, array in inputs.items():
            binding.bind_cpu_input(name, array)
        for name in outputs or self._session.outputNames():
            binding.bind_output(name)
        binding.run()
        return [value.numpy() for value in binding.get_outputs()]


def prepare():
    """À appeler sur le fil principal : un autre fil ne trouve pas les classes de l'appli."""
    _java()


def install():
    module = types.ModuleType("onnxruntime")
    module.InferenceSession = InferenceSession
    module.OrtValue = OrtValue
    module.get_available_providers = lambda: ["CPUExecutionProvider"]
    sys.modules["onnxruntime"] = module
