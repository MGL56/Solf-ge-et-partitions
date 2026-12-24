package org.solfege.pianonotes;

import android.media.AudioFormat;
import android.media.AudioRecord;
import android.media.AudioTimestamp;
import android.media.MediaRecorder;

import java.util.concurrent.ConcurrentLinkedQueue;

/**
 * Micro : reconnaît les notes jouées sur un vrai piano.
 *
 * Un fil lit le micro (22 050 Hz, mono), analyse des trames de 2048 échantillons toutes les
 * 1024 (≈ 46 ms) avec PitchDetector et NoteTracker, et met les notes jouées (numéros MIDI)
 * dans une file que Python vide avec {@link #poll()}. La permission RECORD_AUDIO doit
 * avoir été accordée avant {@link #start()}.
 *
 * Avec {@link #listenFor(int[])} (partition connue), ChordDetector remplace la détection à
 * l'aveugle : les accords sont entendus, mais seulement parmi les notes attendues.
 */
public final class MicInput {

    private static final int RATE = 22050;
    private static final int FRAME = 2048;
    private static final int HOP = 1024;
    private static final double SILENCE = 0.01;

    private static final double SOFT = 0.003;  // notes attendues : on peut écouter plus bas

    private static final ConcurrentLinkedQueue<long[]> QUEUE = new ConcurrentLinkedQueue<>();
    private static volatile int[] expected = null;
    private static volatile long pollTime = 0;
    private static volatile boolean running = false;
    private static volatile double level = 0;
    private static AudioRecord record;
    private static Thread thread;

    private MicInput() {
    }

    public static synchronized boolean start() {
        if (running) {
            return true;
        }
        int min = AudioRecord.getMinBufferSize(RATE, AudioFormat.CHANNEL_IN_MONO,
                AudioFormat.ENCODING_PCM_16BIT);
        try {
            record = new AudioRecord(MediaRecorder.AudioSource.MIC, RATE,
                    AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT,
                    Math.max(min, FRAME * 4));
        } catch (RuntimeException e) {  // permission refusée, micro occupé…
            record = null;
            return false;
        }
        if (record.getState() != AudioRecord.STATE_INITIALIZED) {
            record.release();
            record = null;
            return false;
        }
        QUEUE.clear();
        expected = null;
        level = 0;
        running = true;
        record.startRecording();
        thread = new Thread(MicInput::loop, "MicInput");
        thread.start();
        return true;
    }

    public static synchronized void stop() {
        running = false;
        if (thread != null) {
            try {
                thread.join(500);
            } catch (InterruptedException ignored) {
                Thread.currentThread().interrupt();
            }
            thread = null;
        }
        if (record != null) {
            try {
                record.stop();
            } catch (IllegalStateException ignored) {
                // déjà arrêté
            }
            record.release();
            record = null;
        }
    }

    /** Niveau sonore de la dernière trame (moyenne quadratique, entre 0 et 1). */
    public static double level() {
        return level;
    }

    /** Prochaine note jouée (numéro MIDI), ou -1 s'il n'y en a pas. */
    public static int poll() {
        long[] v = QUEUE.poll();
        if (v == null) {
            return -1;
        }
        pollTime = v[1];
        return (int) v[0];
    }

    /** Instant de l'attaque de la dernière note renvoyée par poll() (System.nanoTime). */
    public static long pollTime() {
        return pollTime;
    }

    /** Notes (numéros MIDI) à guetter, ou null pour reconnaître une note quelconque. */
    public static void listenFor(int[] notes) {
        expected = notes;
    }

    /** Instant où l'échantillon {@code sample} a été capté. */
    private static long timeOf(long sample, long read, AudioTimestamp stamp) {
        if (record.getTimestamp(stamp, AudioTimestamp.TIMEBASE_MONOTONIC)
                == AudioRecord.SUCCESS) {
            return stamp.nanoTime + (sample - stamp.framePosition) * 1_000_000_000L / RATE;
        }
        return System.nanoTime() - (read - sample) * 1_000_000_000L / RATE;
    }

    private static void loop() {
        PitchDetector detector = new PitchDetector(RATE, FRAME);
        NoteTracker tracker = new NoteTracker(SILENCE);
        short[] hop = new short[HOP];
        double[] frame = new double[FRAME];
        ChordDetector chords = new ChordDetector(RATE, SOFT);
        AudioTimestamp stamp = new AudioTimestamp();
        double[] samples = new double[HOP];
        long total = 0;  // échantillons lus depuis le début
        while (running) {
            int read = 0;
            while (read < HOP && running) {
                int n = record.read(hop, read, HOP - read);
                if (n <= 0) {
                    break;
                }
                read += n;
            }
            if (read < HOP) {
                continue;
            }
            System.arraycopy(frame, HOP, frame, 0, FRAME - HOP);
            for (int i = 0; i < HOP; i++) {
                samples[i] = hop[i] / 32768.0;
                frame[FRAME - HOP + i] = samples[i];
            }
            total += HOP;
            level = PitchDetector.rms(frame);
            int[] wanted = expected;
            if (wanted != null) {
                for (ChordDetector.Event e : chords.feed(samples, HOP, wanted)) {
                    QUEUE.add(new long[]{e.midi, timeOf(e.sample, total, stamp)});
                }
                continue;
            }
            int midi = level < SILENCE ? -1 : PitchDetector.midi(detector.frequency(frame));
            int played = tracker.feed(level, midi);
            if (played >= 21 && played <= 108) {
                QUEUE.add(new long[]{played, System.nanoTime()});
            }
        }
    }
}
