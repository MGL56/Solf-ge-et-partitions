import org.solfege.pianonotes.NoteTracker;
import org.solfege.pianonotes.PitchDetector;

import java.util.Random;

/** Tests de PitchDetector et NoteTracker (lancés par tests/test_java.py). */
public class PitchTest {
    static final int RATE = 22050, FRAME = 2048;

    static double[] tone(int midi, double amp, Random rng) {
        double f = 440 * Math.pow(2, (midi - 69) / 12.0);
        double[] x = new double[FRAME];
        double[] partials = {1.0, 0.6, 0.35, 0.2, 0.12, 0.08};
        for (int i = 0; i < FRAME; i++) {
            double t = (double) i / RATE, v = 0;
            for (int k = 0; k < partials.length; k++) {
                double fk = f * (k + 1) * Math.sqrt(1 + 0.0004 * (k + 1) * (k + 1));  // inharmonicité
                if (fk < RATE / 2.0) v += partials[k] * Math.sin(2 * Math.PI * fk * t + k);
            }
            x[i] = amp * v / 2.3 + 0.002 * rng.nextGaussian();
        }
        return x;
    }

    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
    }

    public static void main(String[] args) {
        Random rng = new Random(1);
        PitchDetector d = new PitchDetector(RATE, FRAME);
        int wrong = 0;
        for (int m = 36; m <= 96; m++) {  // Do2 … Do7
            int got = PitchDetector.midi(d.frequency(tone(m, 0.3, rng)));
            if (got != m) { wrong++; System.out.println("note " + m + " -> " + got); }
        }
        check(wrong == 0, wrong + " notes mal reconnues");
        double[] noise = new double[FRAME];
        for (int i = 0; i < FRAME; i++) noise[i] = 0.05 * rng.nextGaussian();
        check(d.frequency(noise) == -1, "bruit : pas de hauteur");

        NoteTracker t = new NoteTracker(0.01);
        check(t.feed(0.2, 60) == -1, "une trame ne suffit pas");
        check(t.feed(0.2, 60) == 60, "deux trames : note jouée");
        check(t.feed(0.18, 60) == -1, "note tenue : une seule fois");
        check(t.feed(0.4, 60) == 60, "note rejouée (nouvelle attaque, hauteur déjà stable)");
        check(t.feed(0.38, 60) == -1, "puis tenue");
        check(t.feed(0.3, 64) == -1 && t.feed(0.3, 64) == 64, "nouvelle note");
        check(t.feed(0.001, -1) == -1, "silence");
        check(t.feed(0.2, 64) == -1 && t.feed(0.2, 64) == 64, "après un silence");
        check(t.feed(0.009, -1) == -1 && t.feed(0.012, 64) == -1 && t.feed(0.012, 64) == -1,
                "son qui s'éteint autour du seuil : pas rejoué");
        System.out.println("OK");
    }
}
