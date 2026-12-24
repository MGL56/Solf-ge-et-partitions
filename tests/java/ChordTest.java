import org.solfege.pianonotes.ChordDetector;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.TreeSet;

/**
 * ChordDetector sur les sons de piano de l'appli (dossier en argument) : suites de notes et
 * d'accords mélangés, avec du bruit de fond. Lancé par tests/test_java.py.
 */
public class ChordTest {
    static final int RATE = 22050, STEP = 8000;  // une attaque toutes les 363 ms
    static final Map<Integer, double[]> SOUNDS = new HashMap<>();

    static double[] sound(String dir, int midi) throws Exception {
        if (!SOUNDS.containsKey(midi)) {
            byte[] b = Files.readAllBytes(Paths.get(dir, "note_" + midi + ".wav"));
            ByteBuffer buf = ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);
            double[] x = new double[(b.length - 44) / 4];  // 44 100 Hz → 22 050 Hz
            for (int i = 0; i < x.length; i++) {
                x[i] = (buf.getShort(44 + 4 * i) + buf.getShort(46 + 4 * i)) / 65536.0;
            }
            SOUNDS.put(midi, x);
        }
        return SOUNDS.get(midi);
    }

    static int notes, heard, late, asked, wrong;

    /** Joue {@code played[i]} et n'écoute que {@code expected[i]} autour de la i-ème attaque. */
    static void run(String dir, List<int[]> played, List<int[]> expected, Random rng, boolean good)
            throws Exception {
        double[] x = new double[STEP * (played.size() + 2)];
        for (int i = 0; i < x.length; i++) x[i] = 0.001 * rng.nextGaussian();
        for (int c = 0; c < played.size(); c++) {
            for (int midi : played.get(c)) {
                double[] s = sound(dir, midi);
                double gain = 0.3 + 0.3 * rng.nextDouble();
                int start = STEP * (c + 1) + rng.nextInt(300);
                int held = STEP * (1 + rng.nextInt(2));  // parfois tenue sur la suivante
                for (int i = 0; i < s.length && start + i < x.length && i < held + 1500; i++) {
                    x[start + i] += gain * s[i] * Math.min(1, (held + 1500 - i) / 1500.0);
                }
            }
        }
        ChordDetector d = new ChordDetector(RATE, 0.003);
        List<TreeSet<Integer>> found = new ArrayList<>();
        for (int i = 0; i < played.size(); i++) found.add(new TreeSet<>());
        double[] hop = new double[1024];
        for (int at = 0; at + 1024 <= x.length; at += 1024) {
            System.arraycopy(x, at, hop, 0, 1024);
            // Une attaque est jugée 4352 échantillons plus tard (et datée à 256 près).
            int c = Math.max(0, Math.min(played.size() - 1, (at + 1024 - 4352 + 300) / STEP - 1));
            for (ChordDetector.Event e : d.feed(hop, 1024, expected.get(c))) {
                long off = e.sample - STEP * (c + 1);
                if (good && Math.abs(off) > RATE * 0.06) { late++; continue; }
                found.get(c).add(e.midi);
            }
        }
        for (int c = 0; c < played.size(); c++) {
            if (good) { notes += expected.get(c).length; heard += found.get(c).size(); }
            else { asked += expected.get(c).length; wrong += found.get(c).size(); }
        }
    }

    static int[] chord(Random rng, int size) {
        TreeSet<Integer> set = new TreeSet<>();
        if (size > 1) set.add(36 + rng.nextInt(19));  // main gauche
        while (set.size() < size) set.add((size == 1 ? 40 : 57) + rng.nextInt(size == 1 ? 45 : 26));
        return set.stream().mapToInt(i -> i).toArray();
    }

    static int[] shift(int[] notes, int by) {
        int[] out = new int[notes.length];
        for (int i = 0; i < out.length; i++) out[i] = notes[i] + by;
        return out;
    }

    public static void main(String[] args) throws Exception {
        Random rng = new Random(args.length > 1 ? Long.parseLong(args[1]) : 3);
        boolean ok = true;
        for (int size = 1; size <= 4; size++) {
            notes = heard = late = 0;
            StringBuilder line = new StringBuilder(size + " note(s) : ");
            List<List<int[]>> songs = new ArrayList<>();
            for (int s = 0; s < 4; s++) {
                List<int[]> song = new ArrayList<>();
                for (int i = 0; i < 16; i++) song.add(chord(rng, size));
                songs.add(song);
                run(args[0], song, song, rng, true);
            }
            double recall = (double) heard / notes;
            line.append(String.format("entendues %.1f %%, mal datées %d", 100 * recall, late));
            ok &= recall >= 0.9;
            for (int by : new int[]{1, -1, 2, 12, -12}) {
                if (size > 1 && Math.abs(by) == 12) continue;
                asked = wrong = 0;
                for (List<int[]> song : songs) {
                    List<int[]> other = new ArrayList<>();
                    for (int[] c : song) other.add(shift(c, by));
                    run(args[0], song, other, rng, false);
                }
                double rate = (double) wrong / asked;
                line.append(String.format(" ; décalées de %+d : %.1f %% acceptées", by, 100 * rate));
                ok &= rate <= (size == 1 ? 0.1 : 0.2);
            }
            System.out.println(line);
        }
        System.out.println(ok ? "OK" : "ÉCHEC");
        if (!ok) System.exit(1);
    }
}
