"""Recette OpenCV allégée pour python-for-android.

La recette officielle compile tous les modules (vidéo, réseaux de neurones, assemblage de
photos...). La lecture d'une page (``solfege/vendor/homr``) n'a besoin que du traitement
d'image : on ne garde que ces modules, pour un APK plus petit et une compilation plus courte.

Le correctif est une copie de celui de la recette officielle : python-for-android le cherche
dans le dossier de la recette locale.
"""
from os.path import join

from pythonforandroid.recipes.opencv import OpenCVRecipe

# KleidiCV : accélérateur facultatif, téléchargé d'un autre site pendant la compilation.
OPTIONS = """set(BUILD_LIST "core,imgproc,imgcodecs,python3" CACHE STRING "" FORCE)  # p4a: options
set(WITH_KLEIDICV OFF CACHE BOOL "" FORCE)
"""


class LightOpenCVRecipe(OpenCVRecipe):
    generated_libraries = [
        "libopencv_core.so",
        "libopencv_imgproc.so",
        "libopencv_imgcodecs.so",
    ]

    def build_arch(self, arch):
        path = join(self.get_build_dir(arch.arch), "CMakeLists.txt")
        with open(path, encoding="utf-8") as f:
            text = f.read()
        if "p4a: options" not in text:
            with open(path, "w", encoding="utf-8") as f:
                f.write(OPTIONS + text)
        super().build_arch(arch)


recipe = LightOpenCVRecipe()
