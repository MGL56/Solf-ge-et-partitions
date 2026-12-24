"""Hook python-for-android : receiver des rappels et règles de sauvegarde dans le manifeste.

Appelé par p4a (option ``p4a.hook`` de buildozer.spec) après la génération
de ``src/main/AndroidManifest.xml`` et avant la compilation Gradle.
"""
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


def _patch(manifest: Path):
    text = manifest.read_text(encoding="utf-8")
    if "ReminderReceiver" in text:
        return
    text = text.replace("</application>", RECEIVER + "</application>", 1)
    text = text.replace("<application ", "<application " + BACKUP_ATTRIBUTES, 1)
    manifest.write_text(text, encoding="utf-8")


def after_apk_build(toolchain):
    dist_dir = Path(toolchain._dist.dist_dir)
    xml_dir = dist_dir / "src" / "main" / "res" / "xml"
    xml_dir.mkdir(parents=True, exist_ok=True)
    for name, rules in BACKUP_RULES.items():
        (xml_dir / name).write_text(rules, encoding="utf-8")
    for manifest in (dist_dir / "src" / "main" / "AndroidManifest.xml", dist_dir / "AndroidManifest.xml"):
        if manifest.exists():
            _patch(manifest)
