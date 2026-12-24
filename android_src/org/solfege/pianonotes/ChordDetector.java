package org.solfege.pianonotes;

import java.util.ArrayList;
import java.util.List;

/**
 * Vérifie que des notes connues d'avance (celles de la partition) viennent d'être jouées,
 * seules ou en accord.
 *
 * Chaque attaque est repérée par la montée soudaine du spectre. Les spectres juste après et
 * juste avant sont ensuite comparés : une note attendue est retenue si ses harmoniques sont
 * présentes et ont augmenté (une note encore tenue ne compte donc pas). Une note qui n'est pas
 * attendue n'est jamais signalée. Sans dépendance à Android (testable sur ordinateur).
 */
public final class ChordDetector {

    /** Note entendue ; {@code sample} : position de l'attaque depuis le premier échantillon. */
    public static final class Event {
        public final int midi;
        public final long sample;

        Event(int midi, long sample) {
            this.midi = midi;
            this.sample = sample;
        }
    }

    private static final int HOP = 256;  // finesse de l'attaque : 12 ms à 22 050 Hz
    private static final int SHORT = 1024;  // trame du suivi des attaques
    private static final int LONG = 4096;  // trame de la vérification des notes
    private static final int PADDED = 8192;
    private static final int SKIP = 256;  // le bruit du marteau est laissé de côté
    private static final int HISTORY = 16384;  // puissance de 2
    private static final int GAP = 5;  // trames au moins entre deux attaques
    private static final int PARTIALS = 6;

    private final int rate;
    private final double silence;
    private final double[] ring = new double[HISTORY];
    private final double[] previous = new double[SHORT / 2];
    private final double[] flux = new double[24];
    private final List<Long> onsets = new ArrayList<>();
    private long total = 0;
    private long frames = 0;
    private long lastOnset = -GAP;

    public ChordDetector(int rate, double silence) {
        this.rate = rate;
        this.silence = silence;
    }

    /** Ajoute {@code n} échantillons (entre -1 et 1) ; renvoie les notes attendues entendues. */
    public List<Event> feed(double[] samples, int n, int[] expected) {
        List<Event> out = new ArrayList<>();
        for (int i = 0; i < n; i++) {
            ring[(int) (total & (HISTORY - 1))] = samples[i];
            total++;
            if (total % HOP == 0) {
                step();
                while (!onsets.isEmpty() && total >= onsets.get(0) + SKIP + LONG) {
                    verify(onsets.remove(0), expected, out);
                }
            }
        }
        return out;
    }

    /** Suivi des attaques : somme des hausses du spectre (en échelle logarithmique). */
    private void step() {
        double[] mag = spectrum(total - SHORT, SHORT, SHORT);
        double sum = 0;
        for (int k = 1; k < previous.length; k++) {
            double v = Math.log(1 + 300 * mag[k]);
            sum += Math.max(0, v - previous[k]);
            previous[k] = v;
        }
        double mean = 0;
        for (double f : flux) {
            mean += f / flux.length;
        }
        flux[(int) (frames % flux.length)] = sum;
        if (sum > 2.0 * mean + 3 && frames - lastOnset >= GAP
                && level(total - HOP, HOP) > silence) {
            lastOnset = frames;
            onsets.add(total - HOP);
        }
        frames++;
    }

    private void verify(long onset, int[] expected, List<Event> out) {
        if (expected == null || expected.length == 0) {
            return;
        }
        double[] after = spectrum(onset + SKIP, LONG, PADDED);
        double[] before = spectrum(onset - LONG, LONG, PADDED);
        double top = 0;
        for (double v : after) {
            top = Math.max(top, v);
        }
        for (int midi : expected) {
            if (played(midi, expected, after, before, top)
                    && !lowerOctave(midi, expected, after, before, top)) {
                out.add(new Event(midi, onset));
            }
        }
    }

    private boolean played(int midi, int[] expected, double[] after, double[] before,
                           double top) {
        double[] fresh = partials(midi, after, before, top);
        int count = 0;
        double sum = 0;
        for (double f : fresh) {
            count += f > 0 ? 1 : 0;
            sum += f;
        }
        if (sum < 0.05 * top) {
            return false;  // résonance d'une autre corde
        }
        // Sans harmoniques impaires, c'est l'octave du dessus qui a été jouée.
        if (!contains(expected, midi + 12) && odd(fresh) < 0.1 * even(fresh)) {
            return false;
        }
        if (midi < 48) {  // fondamentale souvent inaudible au micro d'un téléphone
            return count >= 3;
        }
        return fresh[0] > 0 && (count >= 2 || midi >= 84);
    }

    /** Vrai si le son vient plutôt de la même note une octave plus bas (non attendue). */
    private boolean lowerOctave(int midi, int[] expected, double[] after, double[] before,
                                double top) {
        if (contains(expected, midi - 12)) {
            return false;
        }
        // Les harmoniques impaires de l'octave du dessous n'appartiennent pas à cette note ;
        // on ignore celles qu'une autre note attendue explique.
        double[] low = partials(midi - 12, after, before, top);
        for (int k = 0; k < PARTIALS; k += 2) {
            if (explained(frequency(midi - 12) * (k + 1), midi, expected)) {
                low[k] = 0;
            }
        }
        return odd(low) > 0.15 * even(low);
    }

    private static boolean contains(int[] notes, int midi) {
        for (int n : notes) {
            if (n == midi) {
                return true;
            }
        }
        return false;
    }

    private static double odd(double[] partials) {
        return Math.max(partials[0], Math.max(partials[2], partials[4]));
    }

    private static double even(double[] partials) {
        return Math.max(partials[1], Math.max(partials[3], partials[5]));
    }

    private static double frequency(int midi) {
        return 440 * Math.pow(2, (midi - 69) / 12.0);
    }

    /** Vrai si {@code f} est une harmonique d'une note attendue autre que {@code midi}. */
    private static boolean explained(double f, int midi, int[] expected) {
        for (int other : expected) {
            double ratio = f / frequency(other);
            long k = Math.round(ratio);
            if (other != midi && k >= 1 && k <= 12 && Math.abs(ratio / k - 1) < 0.025) {
                return true;
            }
        }
        return false;
    }

    /** Amplitude de chaque harmonique qui a un pic net à la bonne fréquence, plus fort qu'avant
     * l'attaque ; 0 pour les autres. */
    private double[] partials(int midi, double[] after, double[] before, double top) {
        double[] fresh = new double[PARTIALS];
        double f0 = frequency(midi);
        double bin = (double) rate / PADDED;
        for (int k = 1; k <= PARTIALS; k++) {
            double center = f0 * k * Math.sqrt(1 + 0.0003 * k * k) / bin;
            double reach = Math.max(1.0, center * 0.02);  // environ un tiers de demi-ton
            int from = (int) Math.ceil(center - reach), to = (int) Math.floor(center + reach);
            if (to + 1 >= after.length) {
                break;
            }
            for (int i = Math.max(1, from); i <= to; i++) {
                if (after[i] >= after[i - 1] && after[i] >= after[i + 1]
                        && after[i] > 0.004 * top && after[i] > 1.3 * before[i]
                        && after[i] > 0.3 * around(after, center)) {
                    fresh[k - 1] = Math.max(fresh[k - 1], after[i]);
                }
            }
        }
        return fresh;
    }

    /** Maximum du spectre à moins d'un demi-ton et quart : écarte les rebonds d'une note voisine. */
    private static double around(double[] mag, double center) {
        int reach = (int) Math.max(4, center * 0.075);
        double max = 0;
        for (int i = Math.max(1, (int) center - reach); i <= center + reach && i < mag.length; i++) {
            max = Math.max(max, mag[i]);
        }
        return max;
    }

    private double at(long position) {
        return position < 0 || position >= total ? 0 : ring[(int) (position & (HISTORY - 1))];
    }

    private double level(long start, int n) {
        double sum = 0;
        for (int i = 0; i < n; i++) {
            sum += at(start + i) * at(start + i);
        }
        return Math.sqrt(sum / n);
    }

    /** Amplitudes du spectre de {@code n} échantillons (fenêtre de Hann, complétés à {@code size}). */
    private double[] spectrum(long start, int n, int size) {
        double[] re = new double[size], im = new double[size];
        for (int i = 0; i < n; i++) {
            re[i] = at(start + i) * (0.5 - 0.5 * Math.cos(2 * Math.PI * i / n)) * 4 / n;
        }
        fft(re, im);
        double[] mag = new double[size / 2];
        for (int i = 0; i < mag.length; i++) {
            mag[i] = Math.hypot(re[i], im[i]);
        }
        return mag;
    }

    private static void fft(double[] re, double[] im) {
        int n = re.length;
        for (int i = 1, j = 0; i < n; i++) {
            int bit = n >> 1;
            for (; (j & bit) != 0; bit >>= 1) {
                j ^= bit;
            }
            j ^= bit;
            if (i < j) {
                double t = re[i];
                re[i] = re[j];
                re[j] = t;
                t = im[i];
                im[i] = im[j];
                im[j] = t;
            }
        }
        for (int len = 2; len <= n; len <<= 1) {
            double wr = Math.cos(2 * Math.PI / len), wi = -Math.sin(2 * Math.PI / len);
            for (int i = 0; i < n; i += len) {
                double cr = 1, ci = 0;
                for (int k = i; k < i + len / 2; k++) {
                    int m = k + len / 2;
                    double xr = re[m] * cr - im[m] * ci, xi = re[m] * ci + im[m] * cr;
                    re[m] = re[k] - xr;
                    im[m] = im[k] - xi;
                    re[k] += xr;
                    im[k] += xi;
                    double t = cr * wr - ci * wi;
                    ci = cr * wi + ci * wr;
                    cr = t;
                }
            }
        }
    }
}
