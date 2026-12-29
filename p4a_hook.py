"""Hook python-for-android : receiver des rappels et règles de sauvegarde dans le manifeste,
réglages de Gradle, identifiant de la version Play Store.

Appelé par p4a (option ``p4a.hook`` de buildozer.spec) après la génération
de ``src/main/AndroidManifest.xml`` et avant la compilation Gradle.
"""
import os
from pathlib import Path

RECEIVER = """
    <receiver android:name="org.solfege.pianonotes.ReminderReceiver" android:exported="true">
        <intent-filter>
            <action android:name="android.intent.action.BOOT_COMPLETED" />
            <action android:name="android.intent.action.MY_PACKAGE_REPLACED" />
        </intent-filter>
    </receiver>
"""

# Sauvegarde Google : 25 Mo au plus, sinon rien n'est gardé. On n'y met que auto.zip (voir
# solfege/core/backup.py). Android 12 et plus lit le premier fichier, les autres le second.
KEEP = '<include domain="file" path="backup/auto.zip" />'
BACKUP_RULES = {
    "sauvegarde_android12.xml": f"""<?xml version="1.0" encoding="utf-8"?>
<data-extraction-rules>
    <cloud-backup>{KEEP}</cloud-backup>
    <device-transfer>{KEEP}</device-transfer>
</data-extraction-rules>
""",
    "sauvegarde.xml": f"""<?xml version="1.0" encoding="utf-8"?>
<full-backup-content>{KEEP}</full-backup-content>
""",
}
BACKUP_ATTRIBUTES = ('android:dataExtractionRules="@xml/sauvegarde_android12" '
                     'android:fullBackupContent="@xml/sauvegarde" ')
# Appli qui vise Android 16 : sans cela, le bouton Retour n'arrive plus jusqu'à Kivy.
BACK_ATTRIBUTE = 'android:enableOnBackInvokedCallback="false" '

# ONNX Runtime est livré pour quatre types de processeurs (50 Mo de trop) : on ne garde que
# celui de l'APK (android.archs).
JNI_LIBS = "jniLibs {"
OTHER_ARCHS = """
            excludes += ['lib/armeabi-v7a/**', 'lib/x86/**', 'lib/x86_64/**']"""
# Version Play Store : une autre appli pour Android, à côté de l'APK. Seul l'identifiant
# change ; les classes Java restent dans org.solfege.pianonotes.
DEFAULT_CONFIG = "defaultConfig {"
GRADLE_MEMORY = "org.gradle.jvmargs=-Xmx2g -Dfile.encoding=UTF-8\n"  # 512 Mo ne suffisent plus


def _patch_gradle(dist_dir: Path):
    build = dist_dir / "build.gradle"
    text = build.read_text(encoding="utf-8")
    if OTHER_ARCHS not in text:
        if JNI_LIBS not in text:
            raise RuntimeError("build.gradle : bloc jniLibs introuvable (p4a a changé)")
        build.write_text(text.replace(JNI_LIBS, JNI_LIBS + OTHER_ARCHS, 1), encoding="utf-8")
    app_id = os.environ.get("PLAY_APP_ID")
    if app_id:
        text = build.read_text(encoding="utf-8")
        if DEFAULT_CONFIG not in text:
            raise RuntimeError("build.gradle : bloc defaultConfig introuvable (p4a a changé)")
        line = f"\n        applicationId '{app_id}'"
        if line not in text:
            build.write_text(text.replace(DEFAULT_CONFIG, DEFAULT_CONFIG + line, 1), encoding="utf-8")
    properties = dist_dir / "gradle.properties"
    text = properties.read_text(encoding="utf-8") if properties.exists() else ""
    if "org.gradle.jvmargs" not in text:
        properties.write_text(text.rstrip() + "\n" + GRADLE_MEMORY, encoding="utf-8")


def _patch(manifest: Path):
    text = manifest.read_text(encoding="utf-8")
    if "ReminderReceiver" in text:
        return
    text = text.replace("</application>", RECEIVER + "</application>", 1)
    text = text.replace("<application ", "<application " + BACKUP_ATTRIBUTES + BACK_ATTRIBUTE, 1)
    manifest.write_text(text, encoding="utf-8")


def after_apk_build(toolchain):
    dist_dir = Path(toolchain._dist.dist_dir)
    _patch_gradle(dist_dir)
    xml_dir = dist_dir / "src" / "main" / "res" / "xml"
    xml_dir.mkdir(parents=True, exist_ok=True)
    for name, rules in BACKUP_RULES.items():
        (xml_dir / name).write_text(rules, encoding="utf-8")
    for manifest in (dist_dir / "src" / "main" / "AndroidManifest.xml", dist_dir / "AndroidManifest.xml"):
        if manifest.exists():
            _patch(manifest)
