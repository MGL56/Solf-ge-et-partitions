"""Hook python-for-android : déclare le receiver des rappels dans le manifeste.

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


def _patch(manifest: Path):
    text = manifest.read_text(encoding="utf-8")
    if "ReminderReceiver" in text:
        return
    manifest.write_text(text.replace("</application>", RECEIVER + "</application>", 1), encoding="utf-8")


def after_apk_build(toolchain):
    dist_dir = Path(toolchain._dist.dist_dir)
    for manifest in (dist_dir / "src" / "main" / "AndroidManifest.xml", dist_dir / "AndroidManifest.xml"):
        if manifest.exists():
            _patch(manifest)
