package org.solfege.pianonotes;

import android.content.Context;
import android.content.pm.PackageManager;
import android.media.midi.MidiDevice;
import android.media.midi.MidiDeviceInfo;
import android.media.midi.MidiManager;
import android.media.midi.MidiOutputPort;
import android.media.midi.MidiReceiver;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;

import java.io.IOException;
import java.util.concurrent.ConcurrentLinkedQueue;

/**
 * Clavier MIDI (USB, ou Bluetooth déjà appairé) : les notes appuyées (numéros MIDI)
 * arrivent dans une file que Python vide avec {@link #poll()}.
 *
 * Le premier appareil qui a un port de sortie est ouvert ; un clavier branché plus tard
 * est ouvert dès son arrivée, et fermé s'il est débranché.
 */
public final class MidiInput {

    private static final ConcurrentLinkedQueue<long[]> QUEUE = new ConcurrentLinkedQueue<>();
    private static volatile long pollTime = 0;
    private static MidiManager manager;
    private static MidiManager.DeviceCallback callback;
    private static MidiDevice device;
    private static MidiOutputPort port;
    private static volatile String deviceName = "";
    private static Handler handler;

    private MidiInput() {
    }

    public static boolean available(Context context) {
        return context.getPackageManager().hasSystemFeature(PackageManager.FEATURE_MIDI);
    }

    public static synchronized void start(Context context) {
        if (manager != null || !available(context)) {
            return;
        }
        manager = (MidiManager) context.getSystemService(Context.MIDI_SERVICE);
        if (manager == null) {
            return;
        }
        QUEUE.clear();  // notes d'un usage précédent
        handler = new Handler(Looper.getMainLooper());
        callback = new MidiManager.DeviceCallback() {
            @Override
            public void onDeviceAdded(MidiDeviceInfo info) {
                open(info);
            }

            @Override
            public void onDeviceRemoved(MidiDeviceInfo info) {
                if (device != null && device.getInfo().getId() == info.getId()) {
                    close();
                }
            }
        };
        manager.registerDeviceCallback(callback, handler);
        for (MidiDeviceInfo info : manager.getDevices()) {
            if (open(info)) {
                break;
            }
        }
    }

    public static synchronized void stop() {
        if (manager != null && callback != null) {
            manager.unregisterDeviceCallback(callback);
        }
        close();
        manager = null;
        callback = null;
    }

    /** Nom du clavier ouvert, ou chaîne vide. */
    public static String deviceName() {
        return deviceName;
    }

    /** Prochaine note appuyée (numéro MIDI), ou -1 s'il n'y en a pas. */
    public static int poll() {
        long[] v = QUEUE.poll();
        if (v == null) {
            return -1;
        }
        pollTime = v[1];
        return (int) v[0];
    }

    /** Instant d'appui de la dernière note renvoyée par poll() (System.nanoTime). */
    public static long pollTime() {
        return pollTime;
    }

    private static synchronized boolean open(MidiDeviceInfo info) {
        if (port != null || manager == null || info.getOutputPortCount() == 0) {
            return false;
        }
        manager.openDevice(info, opened -> {
            if (opened == null) {
                return;
            }
            synchronized (MidiInput.class) {
                if (port != null) {  // un autre clavier a été ouvert entre-temps
                    try {
                        opened.close();
                    } catch (IOException ignored) {
                        // rien à faire
                    }
                    return;
                }
                device = opened;
                port = opened.openOutputPort(0);
                if (port != null) {
                    port.connect(new NoteReceiver());
                    deviceName = name(info);
                }
            }
        }, handler);
        return true;
    }

    private static synchronized void close() {
        try {
            if (port != null) {
                port.close();
            }
            if (device != null) {
                device.close();
            }
        } catch (IOException ignored) {
            // appareil déjà parti
        }
        port = null;
        device = null;
        deviceName = "";
    }

    private static String name(MidiDeviceInfo info) {
        Bundle p = info.getProperties();
        String n = p.getString(MidiDeviceInfo.PROPERTY_PRODUCT);
        if (n == null) {
            n = p.getString(MidiDeviceInfo.PROPERTY_NAME);
        }
        return n == null ? "Clavier MIDI" : n;
    }

    /** Lit les messages « note on » (statut courant compris) ; vélocité 0 = note off. */
    static final class NoteReceiver extends MidiReceiver {
        private int status = 0;
        private int data1 = -1;

        @Override
        public void onSend(byte[] msg, int offset, int count, long timestamp) {
            for (int i = offset; i < offset + count; i++) {
                int b = msg[i] & 0xFF;
                if (b >= 0xF8) {
                    continue;  // horloge, active sensing… (temps réel)
                }
                if (b >= 0x80) {
                    status = b < 0xF0 ? b : 0;
                    data1 = -1;
                    continue;
                }
                if ((status & 0xF0) != 0x90) {
                    continue;
                }
                if (data1 < 0) {
                    data1 = b;
                } else {
                    if (b > 0) {
                        QUEUE.add(new long[]{data1, timestamp > 0 ? timestamp : System.nanoTime()});
                    }
                    data1 = -1;
                }
            }
        }
    }
}
