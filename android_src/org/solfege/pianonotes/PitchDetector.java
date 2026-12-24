package org.solfege.pianonotes;

/**
 * Détection de la hauteur d'un son (algorithme YIN, de Cheveigné et Kawahara, 2002).
 *
 * Sans dépendance à Android : testable sur ordinateur (voir tests/java/). Utilisé par
 * MicInput pour reconnaître la note jouée sur un vrai piano.
 */
public final class PitchDetector {

    private final int rate;
    private final int size;
    private final double threshold;
    private final double[] diff;

    public PitchDetector(int rate, int size) {
        this(rate, size, 0.15);
    }

    public PitchDetector(int rate, int size, double threshold) {
        this.rate = rate;
        this.size = size;
        this.threshold = threshold;
        this.diff = new double[size / 2];
    }

    /** Fréquence fondamentale (Hz) d'une trame de {@code size} échantillons, ou -1. */
    public double frequency(double[] x) {
        int half = size / 2;
        int tauMin = Math.max(2, rate / 2200);  // au-dessus du do7 : ignoré
        int tauMax = Math.min(half - 1, rate / 26);  // sous le la0 : ignoré
        // Fonction de différence.
        for (int tau = 1; tau < half; tau++) {
            double sum = 0;
            for (int i = 0; i < half; i++) {
                double d = x[i] - x[i + tau];
                sum += d * d;
            }
            diff[tau] = sum;
        }
        // Différence normalisée par sa moyenne cumulée.
        diff[0] = 1;
        double running = 0;
        for (int tau = 1; tau < half; tau++) {
            running += diff[tau];
            diff[tau] = running == 0 ? 1 : diff[tau] * tau / running;
        }
        // Premier creux sous le seuil.
        int best = -1;
        for (int tau = tauMin; tau <= tauMax; tau++) {
            if (diff[tau] < threshold) {
                while (tau + 1 <= tauMax && diff[tau + 1] < diff[tau]) {
                    tau++;
                }
                best = tau;
                break;
            }
        }
        if (best < 0) {
            return -1;
        }
        // Interpolation parabolique autour du creux.
        double t = best;
        if (best > 1 && best < half - 1) {
            double a = diff[best - 1], b = diff[best], c = diff[best + 1];
            double den = a + c - 2 * b;
            if (den != 0) {
                t = best + (a - c) / (2 * den);
            }
        }
        return rate / t;
    }

    /** Numéro MIDI le plus proche d'une fréquence (la4 = 440 Hz = 69), ou -1. */
    public static int midi(double frequency) {
        if (frequency <= 0) {
            return -1;
        }
        return (int) Math.round(69 + 12 * Math.log(frequency / 440.0) / Math.log(2));
    }

    /** Niveau (moyenne quadratique) d'une trame, entre 0 et 1. */
    public static double rms(double[] x) {
        double sum = 0;
        for (double v : x) {
            sum += v * v;
        }
        return Math.sqrt(sum / x.length);
    }
}
